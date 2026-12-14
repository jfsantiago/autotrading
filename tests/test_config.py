import pytest

from autotrading.config import (
    ENV_LEVERAGE,
    ENV_POSITION_SIZE_PCT,
    assert_position_size_safe,
    assert_take_profit_margin_safe,
    load_config,
)

MINIMAL_CONFIG = """
exchange: binance
timeframe: "1h"
date_range:
  start: "2024-01-01"
  end: "2024-02-01"
initial_capital: 1000
universe:
  stable:
    symbols: ["BTC/USDT"]
    strategy: stable_trend
  volatile:
    symbols: []
    strategy: volatile_breakout
strategy_params:
  stable_trend: {fast_ma: 5, slow_ma: 10, rsi_period: 14, rsi_buy_max: 70, rsi_sell_min: 30}
  volatile_breakout: {pct_change_window: 5, pct_change_threshold: 0.05, volume_window: 20, volume_spike_zscore: 2.0}
risk:
  position_size_pct: 0.04
  take_profit_margin_pct: 0.24
  max_concurrent_positions: 5
  fee_pct: 0.001
output:
  dir: "results"
  save_csv: true
"""


def test_decision_defaults_apply_when_section_absent(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_CONFIG)

    config = load_config(path)

    assert config.decision.news_veto_threshold == -0.5
    assert config.decision.live_lookback_candles == 300
    assert config.news is None


def test_decision_overrides_are_respected(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        MINIMAL_CONFIG
        + """
decision:
  news_veto_threshold: -0.75
  live_lookback_candles: 500
"""
    )

    config = load_config(path)

    assert config.decision.news_veto_threshold == -0.75
    assert config.decision.live_lookback_candles == 500


def test_default_yaml_loads_end_to_end():
    config = load_config("configs/default.yaml")
    assert config.news is not None
    assert config.decision.news_veto_threshold == -0.5
    assert len(config.all_symbols) > 0


def test_long_disabled_symbols_defaults_to_empty(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_CONFIG)

    config = load_config(path)

    assert config.long_disabled_symbols == []


def test_long_disabled_symbols_loaded_from_yaml(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        MINIMAL_CONFIG.replace(
            "  fee_pct: 0.001",
            '  fee_pct: 0.001\n  long_disabled_symbols: ["BTC/USDT"]',
        )
    )

    config = load_config(path)

    assert config.long_disabled_symbols == ["BTC/USDT"]


def test_env_var_overrides_position_size_and_leverage(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_CONFIG + "\nfutures:\n  leverage: 4\n")

    monkeypatch.setenv(ENV_POSITION_SIZE_PCT, "0.08")
    monkeypatch.setenv(ENV_LEVERAGE, "6")

    config = load_config(path)

    assert config.risk.position_size_pct == 0.08
    assert config.futures.leverage == 6


def test_blank_env_var_falls_back_to_yaml(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_CONFIG)

    # python-dotenv sets a blank "KEY=" line to "", not unset — must not
    # break float()/int() conversion.
    monkeypatch.setenv(ENV_POSITION_SIZE_PCT, "")

    config = load_config(path)

    assert config.risk.position_size_pct == 0.04  # from YAML, unaffected


def test_unset_env_var_falls_back_to_yaml(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text(MINIMAL_CONFIG)
    monkeypatch.delenv(ENV_POSITION_SIZE_PCT, raising=False)

    config = load_config(path)

    assert config.risk.position_size_pct == 0.04


@pytest.mark.parametrize("value", [0.01, 0.04, 0.25])
def test_assert_position_size_safe_accepts_in_range(value):
    assert_position_size_safe(value)  # should not raise


@pytest.mark.parametrize("value", [0, -0.1, 0.26, 1.0])
def test_assert_position_size_safe_rejects_out_of_range(value):
    with pytest.raises(ValueError):
        assert_position_size_safe(value)


@pytest.mark.parametrize("value", [0.01, 0.24, 1.0])
def test_assert_take_profit_margin_safe_accepts_in_range(value):
    assert_take_profit_margin_safe(value)  # should not raise


@pytest.mark.parametrize("value", [0, -0.1, 1.01, 5.0])
def test_assert_take_profit_margin_safe_rejects_out_of_range(value):
    with pytest.raises(ValueError):
        assert_take_profit_margin_safe(value)
