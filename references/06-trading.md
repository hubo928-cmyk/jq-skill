# 06 — 交易函数

> 所有"下单 / 撤单 / 查订单"相关的 API。**必须在交易时间调用**——禁止在 `before_trading_start` / `after_trading_end` 中下单。

## 主下单函数

### `order(security, amount, style=None, side='long', pindex=0)` ★

按数量下单。

```python
order('000001.XSHE', 1000)           # 买入 1000 股平安银行
order('000001.XSHE', -1000)          # 卖出 1000 股
order('000001.XSHE', 1000, LimitOrderStyle(15.0))  # 限价单 15 元
order('000001.XSHE', 1000, side='short')  # 融券卖空
```

**返回**：`Order` 对象（成功）/ `None`（失败）

**注意**：amount 必须是整手整数倍——主板 **100** 股、科创板 **688/689 为 200** 股。下单 50 会报错。

### `order_value(security, value, style=None, side='long', pindex=0)` ★

按金额下单（**推荐**）。

```python
order_value('000001.XSHE', 50000)    # 买入 50000 元的平安银行
order_value('000001.XSHE', -30000)   # 卖出 30000 元
```

**为什么推荐**：自动按当前价计算 amount，并向下取整到 100 股的整数倍。比手算除法更安全。

### `order_target(security, amount, style=None, side='long', pindex=0)` ★

调整目标持仓数量。

```python
order_target('000001.XSHE', 0)       # 清仓
order_target('000001.XSHE', 1000)    # 调整到 1000 股
```

**用途**：调仓最常用。`order_target(s, 0)` = 卖光 s。

### `order_target_value(security, value, style=None, side='long', pindex=0)` ★

调整目标持仓**金额**。

```python
order_target_value('000001.XSHE', 50000)  # 调到 50000 元
order_target_value('000001.XSHE', 0)      # 清仓（安全）
```

**等权重调仓**：小资金、首次建仓时可用；**反复调仓 / 多子账户**时要特别小心（见下文「整手陷阱」）。

### `order_market(security, amount, side='long', pindex=0)`

市价单。等价于 `order(security, amount)`（默认就是市价单）。

### `order_lots(security, lots, style=None, ...)`

按手数下单（1 手 = 100 股）。

```python
order_lots('000001.XSHE', 10)   # 买 10 手 = 1000 股
```

---

## 订单查询 / 取消

### `get_open_orders(security=None)`

查询未完成订单。

```python
open_orders = get_open_orders()
for order in open_orders.values():
    print(order.order_id, order.security, order.amount, order.status)
```

**返回**：dict，key 是 order_id，value 是 `Order` 对象。

### `get_orders(security=None, status='all')`

查询订单（含已完成）。`status` 可以是 `'open'` / `'filled'` / `'canceled'` / `'all'`。

### `get_trades()`

查询本日成交记录。

### `cancel_order(order)`

取消订单。

```python
open_orders = get_open_orders()
for order_id, order in open_orders.items():
    if order.security == '000001.XSHE':
        cancel_order(order)
```

可以传 `order_id` 字符串或 `Order` 对象。

---

## 期货专用

### `buy_open(security, amount, style=None, pindex=0)` / `sell_open(...)`

期货开仓（buy 多头 / sell 空头）。

### `buy_close(security, amount, style=None, close_today=False, pindex=0)` / `sell_close(...)`

期货平仓。`close_today=True` 表示平今仓（注意手续费可能不一样）。

详见 `references/12-futures.md`。

---

## 融资融券专用

### `margincash_open(security, amount, style=None, pindex=0)`

融资买入。

### `margincash_close(security, amount, style=None, pindex=0)`

卖券还款。

### `margincash_direct_refund(value, pindex=0)`

直接还款。

### `marginsec_open(security, amount, style=None, pindex=0)`

融券卖出。

### `marginsec_close(security, amount, style=None, pindex=0)`

买券还券。

详见 `references/11-margin-trading.md`。

---

## OrderStyle（订单类型）

### `MarketOrderStyle(price=None)`

市价单（默认）。

### `LimitOrderStyle(limit_price)`

限价单。

```python
order('000001.XSHE', 1000, LimitOrderStyle(15.0))   # 限价 15 元买
order('000001.XSHE', -1000, LimitOrderStyle(20.0))  # 限价 20 元卖
```

详见 `references/07-objects.md`。

---

## 撮合规则要点（来自 14-strategy-engine.md）

- **市价单**：按 `最新价 + 滑点` 撮合
- **限价单**：下单时尝试按最新价撮合，剩余部分挂单，每分钟 bar 结束时尝试按 bar 信息撮合
- **涨停时**：市价买单会被撤销
- **跌停时**：市价卖单会被撤销

详见 `references/14-strategy-engine.md`。

---

## 多投资组合下单

如果用了 `set_subportfolios([...])`，下单时要指定 `pindex`：

```python
order('000001.XSHE', 1000, pindex=0)  # 第一个 sub-portfolio
order('IF2306.CCFX', 1, pindex=1)     # 第二个 sub-portfolio
```

详见 `references/09-multi-portfolio.md`。

---

## ⚠️ 常见运行时错误：开仓数量不能小于 100 / 200

### 错误信息

```
订单委托失败：... error=开仓数量不能小于 100   # 主板/中小板
订单委托失败：... error=开仓数量不能小于 200   # 科创板 688/689
```

| 板块 | 代码前缀 | 最小申报 | 股数取整 |
|---|---|---|---|
| 主板 / 中小板 / 创业板 | 60/00/30 等 | **100 股** | 100 的整数倍 |
| 科创板 | **688** / **689** | **200 股** | 200 的整数倍（首笔）；后续可 1 股递增，但**单笔买入增量仍 ≥200** |

`order` / `order_target` 的目标股数必须符合板块规则；**更常见的是 `order_target` 微调时买入增量不足**（例如已有 250 股、目标 400 股 → 只买 150 股 → 科创板拒单）。

### 为什么 `order_value` 通常安全，而 `order_target_value` / `order_target` 容易踩坑

| API | 行为 | 风险 |
|---|---|---|
| `order_value(s, 50000)` | 按金额**买入**，系统自动向下取整到整手 | 低（增量开仓） |
| `order_target_value(s, 50000)` | 把**总持仓市值**调到 50000 | **高**（见下） |
| `order_target(s, 1000)` | 把**总股数**调到 1000（须为 100 倍数） | 中（需自己取整） |
| `order_lots(s, 5)` | 买 5 手 = 500 股 | 低 |

`order_target_value` 失败的两类典型场景：

1. **微调仓位**：已有 58000 元持仓，目标 58748 元 → 只需再买 ~748 元 ≈ 几十股 **< 100** → 拒单。
3. **科创板微调**：已有 250 股，目标 400 股 → 买入增量 150 **< 200** → 拒单。

### 推荐写法（调仓 / 多策略分仓）

**不要**在循环里裸用 `order_target_value(s, total/N)`；改用 **板块感知整手 + `order_target`**：

```python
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

def order_target_lot(security, target, pindex, current_amount=0, style=None):
    lot = min_lot_for(security)
    target = round_down_lot(target, security)
    if target <= 0:
        return order_target(security, 0, pindex=pindex, style=style) if current_amount else None
    if target == current_amount:
        return None
    delta = target - current_amount
    if delta > 0 and delta < lot:   # 增量买入不足一手 → 跳过，避免拒单
        return None
    return order_target(security, target, pindex=pindex, style=style)
```

完整多策略框架见 `templates/06-multi-strategy-subportfolios.py`（含 `order_target_lot`）。

### 快速决策

- **清仓** → `order_target(s, 0)` 或 `order_target_value(s, 0)` ✅
- **首次按金额买入** → `order_value(s, cash)` ✅
- **等权调仓 / 周期性再平衡** → `order_target(s, 整手股数)` ✅
- **循环里 `order_target_value(s, tv/N)`** → ⚠️ 高概率触发整手错误

---

## 必背规则

1. ⚠️ **主板最小 100 股，科创板 688/689 最小 200 股**
2. ⚠️ **`order_target` 微调时买入增量也必须 ≥ 板块最小申报单位**
3. ⚠️ **增量买入优先 `order_value`**；它会自动向下取整到整手
4. ⚠️ **调仓优先 `order_target_lot` / `min_lot_for`**；不要裸用 `order_target_value` 做周期性再平衡
5. ⚠️ **不要在 `before_trading_start` / `after_trading_end` 下单**——会报错
6. ⚠️ **同一只股票不能同时挂买单和卖单**——会冲突
7. ⚠️ **`order_target(s, 0)` 是清仓的最简单写法**

---

## AI 常编错的下单 API

| AI 编的 | 实际应该用 |
|---|---|
| `place_order(...)` | `order(...)` 或 `order_value(...)` |
| `submit_order(...)` | `order(...)` |
| `buy_stock(s, n)` | `order(s, n)` |
| `sell_stock(s, n)` | `order(s, -n)` |
| `set_position(s, value)` | `order_target(s, 整手股数)` 或 `order_value(s, value)` |
| `close_position(s)` | `order_target(s, 0)` |
| 循环 `order_target_value(s, tv/N)` | `shares_for_value` + `order_target(s, target_shares)` |
