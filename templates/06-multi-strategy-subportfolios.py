# -*- coding: utf-8 -*-
"""
06 — 多策略框架（set_subportfolios 分仓版）

适用场景：在一个回测/模拟盘中运行 2~3 个低相关子策略，各自独立资金与持仓。

架构要点：
    - 用 set_subportfolios 创建多个 stock 子账户，子策略 i 对应 pindex=i
    - 下单统一带 pindex，无需 g.stock_strategy 打标签
    - 子策略收益 = subportfolios[i].total_value / 初始分配资金
    - 公共模块：止损、涨停打开、过滤、record、PrettyTable 持仓汇总

使用方法：
    1. 修改 PORTFOLIO_PROPORTIONS 分配资金比例
    2. 在「策略 N 实现区」填写选股与调仓逻辑
    3. 在 initialize 中取消对应 run_daily / run_weekly 注释
    4. 粘贴到聚宽运行

依赖：PrettyTable（聚宽研究/回测环境通常已预装；若无则自动降级为 log 输出）
"""

from jqdata import *
import numpy as np
import pandas as pd

try:
    import prettytable
    from prettytable import PrettyTable
    HAS_PRETTYTABLE = True
except ImportError:
    HAS_PRETTYTABLE = False


# ====================== 基础配置 ======================

BENCHMARK = '000300.XSHG'
NUM_STRATEGIES = 3
# 各子策略资金占比，长度须为 NUM_STRATEGIES，之和须为 1.0
PORTFOLIO_PROPORTIONS = (0.4, 0.2, 0.4)

# 止损
RUN_STOPLOSS = True
STOPLOSS_LIMIT = 0.12
USE_MOVE_STOPLOSS = False


def initialize(context):
    set_backtest()
    set_params(context)
    setup_subportfolios(context)

    log.set_level('order', 'error')
    log.set_level('system', 'error')

    # ---------- 策略 1 定时任务（pindex=0）----------
    if g.portfolio_value_proportion[0] > 0:
        pass
        # run_weekly(strategy_1_trade, weekday=1, time='09:31')

    # ---------- 策略 2 定时任务（pindex=1）----------
    if g.portfolio_value_proportion[1] > 0:
        pass
        # run_weekly(strategy_2_trade, weekday=1, time='09:32')

    # ---------- 策略 3 定时任务（pindex=2）----------
    if g.portfolio_value_proportion[2] > 0:
        pass
        # run_monthly(strategy_3_trade, monthday=1, time='09:33')

    # ---------- 公共定时任务 ----------
    if RUN_STOPLOSS:
        run_daily(sell_stocks, time='14:50')
    run_daily(check_limit_up, time='09:35')
    run_daily(make_record, time='15:01')
    run_daily(print_summary, time='15:02')


def set_backtest():
    set_option('avoid_future_data', True)
    set_benchmark(BENCHMARK)
    set_option('use_real_price', True)
    set_slippage(FixedSlippage(0.002), type='stock')
    set_slippage(FixedSlippage(0.001), type='fund')
    set_order_cost(OrderCost(
        open_tax=0,
        close_tax=0.001,
        open_commission=3 / 10000,
        close_commission=3 / 10000,
        close_today_commission=0,
        min_commission=5,
    ), type='stock')
    set_order_cost(OrderCost(
        open_tax=0,
        close_tax=0.001,
        open_commission=3 / 10000,
        close_commission=3 / 10000,
        close_today_commission=0,
        min_commission=5,
    ), type='fund')


def set_params(context):
    g.portfolio_value_proportion = list(PORTFOLIO_PROPORTIONS)
    g.num_strategies = NUM_STRATEGIES
    g.run_stoploss = RUN_STOPLOSS
    g.stoploss_limit = STOPLOSS_LIMIT
    g.use_move_stoploss = USE_MOVE_STOPLOSS
    g.stop_loss_tracking = {}
    g.strategy_starting_cash = {}
    g.strategy_value_data = {}


def setup_subportfolios(context):
    """按 PORTFOLIO_PROPORTIONS 初始化子账户；策略 i 使用 pindex=i。"""
    total = context.portfolio.starting_cash
    props = g.portfolio_value_proportion
    if len(props) != g.num_strategies:
        raise ValueError('PORTFOLIO_PROPORTIONS 长度须等于 NUM_STRATEGIES')

    prop_sum = sum(props)
    if abs(prop_sum - 1.0) > 1e-6:
        raise ValueError('PORTFOLIO_PROPORTIONS 之和须为 1.0，当前=%.4f' % prop_sum)

    configs = []
    for i, prop in enumerate(props):
        cash = total * prop
        g.strategy_starting_cash[i] = cash
        configs.append(SubPortfolioConfig(cash=cash, type='stock'))

    set_subportfolios(configs)
    log.info('子账户初始化完成: %s' % [
        (i, props[i], g.strategy_starting_cash[i]) for i in range(g.num_strategies)
    ])


# ====================== 策略 1 实现区（pindex=0）======================

def strategy_1_trade(context):
    """策略 1：在此实现选股与调仓。"""
    pindex = 0
    if g.portfolio_value_proportion[pindex] <= 0:
        return

    # 示例：等权持有 5 只（请替换为真实选股逻辑）
    # date = context.previous_date.strftime('%Y-%m-%d')
    # pool = get_index_stocks(BENCHMARK, date)
    # targets = filter_stocks(context, pool)[:5]
    # rebalance_subportfolio(context, pindex, targets)
    pass


# ====================== 策略 2 实现区（pindex=1）======================

def strategy_2_trade(context):
    """策略 2：在此实现选股与调仓。"""
    pindex = 1
    if g.portfolio_value_proportion[pindex] <= 0:
        return
    pass


# ====================== 策略 3 实现区（pindex=2）======================

def strategy_3_trade(context):
    """策略 3：在此实现选股与调仓。"""
    pindex = 2
    if g.portfolio_value_proportion[pindex] <= 0:
        return
    pass


MIN_LOT_MAIN = 100
MIN_LOT_STAR = 200


def min_lot_for(security):
    if security.startswith('688') or security.startswith('689'):
        return MIN_LOT_STAR
    return MIN_LOT_MAIN


def round_down_lot(shares, security):
    lot = min_lot_for(security)
    return int(shares // lot) * lot


def shares_for_value(price, value, security):
    if price is None or price <= 0 or value <= 0:
        return 0
    return round_down_lot(value / price, security)


def order_target_lot(security, target_amount, pindex, current_amount=0, style=None):
    lot = min_lot_for(security)
    target_amount = round_down_lot(target_amount, security)
    if target_amount <= 0:
        if current_amount > 0:
            return order_target(security, 0, pindex=pindex, style=style)
        return None
    if target_amount < lot:
        return None
    if target_amount == current_amount:
        return None
    delta = target_amount - current_amount
    if delta > 0 and delta < lot:
        return None
    return order_target(security, target_amount, pindex=pindex, style=style)


# ====================== 公共交易函数 ======================

def rebalance_subportfolio(context, pindex, targets, position_scale=0.95):
    """
    在指定子账户内调仓到 targets 列表，等权分配 subportfolio 总资产。
    不同子账户可持有同一只股票（各自 pindex 独立持仓）。
    """
    targets = list(dict.fromkeys(targets))
    if not targets:
        return

    sp = context.subportfolios[pindex]
    current = get_current_data()
    budget = sp.total_value * position_scale

    candidates = []
    for stock in targets:
        if not can_buy(current[stock]):
            continue
        cd = current[stock]
        price = cd.last_price or cd.day_open
        if price is None or price <= 0:
            continue
        candidates.append((stock, price))

    if not candidates:
        return

    per_value = budget / len(candidates)
    valid = []
    for stock, price in candidates:
        lot = min_lot_for(stock)
        if shares_for_value(price, per_value, stock) >= lot:
            valid.append((stock, price))
    if not valid:
        log.warn('子账户%d 单票预算不足 1 手，跳过调仓' % pindex)
        return

    per_value = budget / len(valid)
    valid_stocks = {stock for stock, _ in valid}

    for stock in list(sp.long_positions.keys()):
        if stock not in valid_stocks:
            close_subposition(context, stock, pindex=pindex)

    for stock, price in valid:
        target_amount = shares_for_value(price, per_value, stock)
        lot = min_lot_for(stock)
        if target_amount < lot:
            continue
        pos = sp.long_positions.get(stock)
        current_amount = pos.total_amount if pos else 0
        open_position_by_lot(context, stock, target_amount, pindex, current_amount=current_amount)


def open_position_by_lot(context, security, target_amount, pindex, current_amount=0):
    """在指定子账户按整手目标股数调仓。"""
    log.info('子策略%d 调仓: %s -> %d 股' % (pindex + 1, security, target_amount))
    order = order_target_lot(security, target_amount, pindex, current_amount=current_amount)
    if order:
        log.info('子策略%d 调仓成功: %s' % (pindex + 1, security))
    return order


def open_position(context, security, value, pindex):
    """在指定子账户开仓/加仓（按市值，自动向下取整至整手）。"""
    if value <= 0:
        return None

    sp = context.subportfolios[pindex]
    current = get_current_data()
    cd = current[security]
    price = cd.last_price or cd.day_open
    lot = min_lot_for(security)
    target_amount = shares_for_value(price, value, security)
    if target_amount < lot:
        log.warn('子账户%d %s 预算不足 1 手' % (pindex, security))
        return None

    pos = sp.long_positions.get(security)
    current_amount = pos.total_amount if pos else 0

    max_value = sp.available_cash * 0.98
    max_amount = shares_for_value(price, max_value, security)
    if max_amount < lot:
        log.warn('子账户%d 可用资金不足，跳过 %s' % (pindex, security))
        return None
    if target_amount > max_amount:
        target_amount = max_amount

    log.info('子策略%d 尝试开仓: %s, 目标股数: %d' % (pindex + 1, security, target_amount))
    style = protect_style(security, cd, buy=True)
    order = order_target_lot(
        security, target_amount, pindex,
        current_amount=current_amount, style=style,
    )
    if order:
        log.info('子策略%d 开仓成功: %s' % (pindex + 1, security))
    return order


def close_subposition(context, security, pindex=None):
    """在指定子账户平仓；未传 pindex 时自动查找持仓子账户。"""
    if pindex is None:
        pindex = find_pindex(context, security)
    if pindex is None:
        log.warn('未找到持仓子账户，跳过平仓: %s' % security)
        return None

    if security not in context.subportfolios[pindex].long_positions:
        return None

    log.info('子策略%d 尝试平仓: %s' % (pindex + 1, security))
    order = order_target(security, 0, pindex=pindex)
    if order:
        log.info('子策略%d 平仓成功: %s' % (pindex + 1, security))
    return order


def find_pindex(context, security):
    """查找持有 security 的子账户序号。"""
    for i in range(g.num_strategies):
        sp = context.subportfolios[i]
        pos = sp.long_positions.get(security)
        if pos is not None and pos.total_amount > 0:
            return i
    return None


def my_order_target_value(security, value, pindex=0):
    order = order_target_value(security, value, pindex=pindex)
    if order is None:
        return None

    filled = order.filled if hasattr(order, 'filled') else order.amount
    price = order.price
    if price is None or filled is None or price * filled == 0:
        return order

    name = get_stock_name(security)[:8]
    label = '%s %s:' % (security, name)
    if order.is_buy:
        log.info('买入 %s 价格:%.2f 数量:%s 金额:%.2f pindex=%d' % (
            label.ljust(20), price, filled, price * filled, pindex,
        ))
    else:
        log.info('卖出 %s 价格:%.2f 数量:%s pindex=%d' % (
            label.ljust(20), price, filled, pindex,
        ))
    return order


def sell_stocks(context):
    """各子账户持仓的止盈止损检查。"""
    if not g.run_stoploss:
        return

    current_data = get_current_data()
    for pindex in range(g.num_strategies):
        if g.portfolio_value_proportion[pindex] <= 0:
            continue

        for stock, pos in context.subportfolios[pindex].long_positions.items():
            if current_data[stock].paused:
                continue

            if g.use_move_stoploss:
                _check_trailing_stop(context, stock, pos, current_data, pindex)
            else:
                _check_fixed_stop(context, stock, pos, current_data, pindex)


def _check_trailing_stop(context, stock, pos, current_data, pindex):
    current_price = current_data[stock].last_price
    if current_price is None or current_price <= 0:
        return

    if stock not in g.stop_loss_tracking:
        g.stop_loss_tracking[stock] = max(pos.avg_cost, current_price)
    else:
        g.stop_loss_tracking[stock] = max(g.stop_loss_tracking[stock], current_price)

    highest = g.stop_loss_tracking[stock]
    if current_price <= highest * (1 - g.stoploss_limit):
        log.warn('移动止损: 子策略%d %s' % (pindex + 1, stock))
        close_subposition(context, stock, pindex=pindex)
        g.stop_loss_tracking.pop(stock, None)


def _check_fixed_stop(context, stock, pos, current_data, pindex):
    price = pos.price
    cost = pos.avg_cost
    if cost <= 0 or price is None:
        return

    if price >= cost * 2:
        log.info('止盈: 子策略%d %s 收益 %.2f%%' % (
            pindex + 1, stock, (price / cost - 1) * 100,
        ))
        close_subposition(context, stock, pindex=pindex)
    elif price <= cost * (1 - g.stoploss_limit):
        log.warn('止损: 子策略%d %s 亏损 %.2f%%' % (
            pindex + 1, stock, (1 - price / cost) * 100,
        ))
        close_subposition(context, stock, pindex=pindex)


def check_limit_up(context):
    """检查各子账户中「昨日涨停、今日打开」的标的并卖出。"""
    for pindex in range(g.num_strategies):
        if g.portfolio_value_proportion[pindex] <= 0:
            continue

        holdings = list(context.subportfolios[pindex].long_positions.keys())
        if not holdings:
            continue

        df = get_price(
            holdings,
            end_date=context.previous_date,
            frequency='daily',
            fields=['close', 'high_limit'],
            count=1,
            panel=False,
        )
        if df is None or len(df) == 0:
            continue

        hl = df[df['close'] >= df['high_limit'] * 0.997]['code'].tolist()
        if not hl:
            continue

        current_data = get_current_data()
        for stock in hl:
            cd = current_data[stock]
            if cd.last_price < cd.high_limit * 0.99:
                log.info('涨停打开，子策略%d 卖出 %s' % (pindex + 1, stock))
                close_subposition(context, stock, pindex=pindex)


def transfer_between_strategies(from_pindex, to_pindex, cash):
    """子账户间划转现金（可选，用于动态再平衡）。"""
    if cash <= 0:
        return
    transfer_cash(from_pindex=from_pindex, to_pindex=to_pindex, cash=cash)
    log.info('资金划转: %d -> %d, %.2f' % (from_pindex, to_pindex, cash))


# ====================== 记录与统计 ======================

def make_record(context):
    """按子账户 total_value 记录各策略收益率。"""
    g.strategy_value_data = {}
    for i in range(g.num_strategies):
        prop = g.portfolio_value_proportion[i]
        if prop <= 0:
            continue

        start = g.strategy_starting_cash[i]
        nav = context.subportfolios[i].total_value
        g.strategy_value_data[i] = nav

        if start <= 0:
            continue
        ret = round((nav / start - 1) * 100, 2)
        key = 'strategy_%d' % (i + 1)
        record(**{key: ret})
        log.info('子策略%d 收益率: %.2f%% (NAV=%.2f)' % (i + 1, ret, nav))


def print_summary(context):
    """PrettyTable 打印各子账户持仓与汇总。"""
    total_value = round(context.portfolio.total_value, 2)
    has_position = any(
        len(context.subportfolios[i].long_positions) > 0
        for i in range(g.num_strategies)
    )
    if not has_position:
        log.info('当前总资产: %s, 无持仓' % total_value)
        return

    if not HAS_PRETTYTABLE:
        _print_summary_plain(context, total_value)
        return

    table = PrettyTable([
        '子策略', 'pindex', '代码', '名称', '数量', '成本', '现价',
        '盈亏额', '盈亏率', '市值',
    ])
    table.hrules = prettytable.ALL
    table.align['子策略'] = 'c'
    table.align['pindex'] = 'c'
    table.align['代码'] = 'l'
    table.align['名称'] = 'l'
    for field in ['数量', '成本', '现价', '盈亏额', '盈亏率', '市值']:
        table.align[field] = 'r'

    current_data = get_current_data()
    total_market_value = 0.0

    for pindex in range(g.num_strategies):
        if g.portfolio_value_proportion[pindex] <= 0:
            continue

        sp = context.subportfolios[pindex]
        for stock, pos in sp.long_positions.items():
            current_price = current_data[stock].last_price
            if current_price is None or current_price <= 0:
                continue

            avg_cost = round(pos.avg_cost, 3)
            current_price = round(current_price, 3)
            profit_ratio = (current_price - avg_cost) / avg_cost if avg_cost else 0
            profit_amount = round((current_price - avg_cost) * pos.total_amount, 2)
            market_value = round(pos.total_amount * current_price, 2)
            total_market_value += market_value

            table.add_row([
                pindex + 1,
                pindex,
                stock.split('.')[0],
                get_stock_name(stock),
                pos.total_amount,
                avg_cost,
                current_price,
                profit_amount,
                '%.2f%%' % (profit_ratio * 100),
                market_value,
            ])

        nav = g.strategy_value_data.get(pindex, sp.total_value)
        table.add_row([
            'S%d' % (pindex + 1), '', '', '子账户NAV', '', '', '', '', '', '%.2f' % nav,
        ])

    table.add_row(['', '', '', '持仓市值', '', '', '', '', '', '%.2f' % total_market_value])
    table.add_row(['', '', '', '总资产', '', '', '', '', '', '%.2f' % total_value])
    log.info('\n多策略持仓汇总\n%s' % table)


def _print_summary_plain(context, total_value):
    for pindex in range(g.num_strategies):
        sp = context.subportfolios[pindex]
        log.info('子策略%d NAV=%.2f 持仓数=%d' % (
            pindex + 1, sp.total_value, len(sp.long_positions),
        ))
    log.info('总资产=%.2f' % total_value)


# ====================== 工具函数 ======================

def get_stock_name(security):
    try:
        return get_security_info(security).display_name
    except Exception:
        return '未知'


def filter_stocks(context, stock_list):
    """基础过滤：停牌/ST/退市/科创创业北交/次新/涨跌停。"""
    current_data = get_current_data()
    filtered = []
    today = context.current_dt.date()

    for stock in stock_list:
        cd = current_data[stock]
        if cd.paused or cd.is_st:
            continue
        if '退' in cd.name or 'ST' in cd.name:
            continue
        if stock.startswith(('30', '68', '8', '4')):
            continue

        ipo_date = get_security_info(stock).start_date
        if (today - ipo_date).days < 365:
            continue

        price = cd.last_price
        if price is None or price <= 0:
            continue
        if price >= cd.high_limit or price <= cd.low_limit:
            continue

        filtered.append(stock)
    return filtered


def can_buy(d):
    if d.paused or d.day_open is None:
        return False
    return d.day_open < d.high_limit


def can_sell(d):
    if d.paused or d.day_open is None:
        return False
    return d.day_open > d.low_limit


def ema(series, n):
    return pd.Series(series).ewm(span=n, min_periods=max(1, n - 1), adjust=False).mean()


def macd(close, short=12, long=26, m=9):
    dif = ema(close, short) - ema(close, long)
    dea = ema(dif, m)
    hist = (dif - dea) * 2
    return dif, dea, hist


def after_code_changed(context):
    """热更新后重新初始化子账户参数（比例变更需重新回测）。"""
    set_params(context)
