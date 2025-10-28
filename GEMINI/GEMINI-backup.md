* 需要处理的数据格式是
```json
{
  # 以下为饰品元数据
  "_id": "饰品记录在数据库内的 ID，无实际意义",
  "hash_name": "饰品在 Steam Market 的 hash name（唯一）",
  "appid": "饰品所属游戏的 APPID, 570 为 Dota2, 730 为 CS2",
  "cn_name": "饰品的中文名",
  "en_name": "饰品的英文名",

  "meta_info.steam_name_id": "饰品在 Steam Market 的 nameid",
  "meta_info.buff_id": "饰品在 BUFF 的 ID",
  "meta_info.igxe_id": "饰品在 IGXE 的 ID",
  "meta_info.c5_id": "饰品在 C5 的 ID",
  "meta_info.uuyp_id": "饰品在 UUYP 的 ID",

  # 以下为饰品的更新状态信息
  "weighted_ratio": "饰品的加权挂刀比例，用于更新优先级排序，可忽略",
  "update_time": "饰品信息的更新时间（对于 Base 中的数据，更新以下所有字段；对于 Priority 中的数据，更新除 steam_volume 与第三方平台求购信息外的字段",

  # 以下由 https://steamcommunity.com/market/priceoverview 接口返回
  "steam_volume.volume": "饰品在 Steam Market 的 24 小时交易量",
  "steam_volume.lowest_price": "饰品在 Steam Market 成交的最低价格（存疑）",
  "steam_volume.median_price": "饰品在 Steam Market 成交的中位数价格（存疑）",

  # 以下由 https://steamcommunity.com/market/itemordershistogram 接口返回
  "steam_order.buy_order_count": "饰品在 Steam Market 的求购单总数",
  "steam_order.buy_orders": "饰品在 Steam Market 的求购单价格及数量，格式为 (价格, 该价格对应数量)",
  "steam_order.buy_price": "饰品在 Steam Market 的求购单最高价格",
  "steam_order.safe_buy_price": "饰品在 Steam Market 的求购单第五位价格",
  "steam_order.sell_order_count": "饰品在 Steam Market 的寄售单总数",
  "steam_order.sell_orders": "饰品在 Steam Market 的寄售单价格及数量，格式为 (价格, 该价格对应数量)",
  "steam_order.sell_price": "饰品在 Steam Market 的寄售单最低价格",

  # 以下为第三方平台信息，其中 PLATFORM 为 buff, igxe, c5, uuyp 之一
  "PLATFORM_sell.count": "饰品在 PLATFORM 的寄售单总数",
  "PLATFORM_sell.orders": "饰品在 PLATFORM 的前十个寄售单价格",
  "PLATFORM_sell.price": "饰品在 PLATFORM 的寄售单最低价格",
  "PLATFORM_buy.count": "饰品在 PLATFORM 的求购单总数",
  "PLATFORM_buy.orders": "饰品在 PLATFORM 的前十个求购单价格（详见下方备注）",
  "PLATFORM_buy.price": "饰品在 PLATFORM 的求购单最高价格（详见下方备注）",

  # 以下为挂刀比例相关信息，如果自行计算可忽略
  "metrics.steam_buy_price": "以 Steam 最高求购价卖出后的收入（税后）",
  "metrics.steam_safe_buy_price": "以 Steam 第三位求购价卖出后的收入（税后）",
  "metrics.steam_sell_price": "以 Steam 最低寄售价卖出后的收入（税后）",
  "metrics.steam_median_sale_price": "以 Steam 24 小时内成交价中位数价格卖出后的收入（税后）",
  "metrics.PLATFORM_buy_price": "在 PLATFORM 以最高寄售价购入的成本",
  "metrics.PLATFORM_buy_ratio": "在 PLATFORM 以上述价格买入饰品，以 Steam 最高求购价卖出后的挂刀比例 (税后)",
  "metrics.PLATFORM_safe_buy_ratio": "在 PLATFORM 以上述价格买入饰品，以 Steam 第五位求购价卖出后的挂刀比例 (税后)",
  "metrics.PLATFORM_sell_ratio": "在 PLATFORM 以上述价格买入饰品，以 Steam 最低寄售价卖出后的挂刀比例 (税后)",
  "metrics.PLATFORM_median_sale_ratio": "在 PLATFORM 以上述价格买入饰品，以 Steam 24 小时内成交价中位数价格卖出后的挂刀比例 (税后)",
}
```

这是一个确定的json文件结构例子
```json
{
    "_id": "65c66eec20240ba7965e39a1",
    "hash_name": "M4A1-S | Nitro (Well-Worn)",
    "appid": 730,
    "cn_name": "M4A1 消音型 | 氮化处理 (破损不堪)",
    "en_name": "M4A1-S | Nitro (Well-Worn)",
    "meta_info": {
        "steam_name_id": 2389312,
        "class_id": 6172836078,
        "buff_id": 35246,
        "igxe_id": 11644,
        "c5_id": 23645,
        "uuyp_id": 49237
    },
    "buff_buy": {
        "price": 1.6,
        "orders": [
            1.6,
            1.5
        ],
        "count": 37
    },
    "buff_sell": {
        "price": 2.67,
        "orders": [
            2.67,
            2.68,
            2.69,
            2.69,
            2.69,
            2.69,
            2.69,
            2.69,
            2.69,
            2.69
        ],
        "count": 91
    },
    "c5_buy": {
        "price": null,
        "orders": [],
        "count": 0
    },
    "c5_sell": {
        "price": null,
        "orders": [],
        "count": 0
    },
    "igxe_buy": {
        "price": null,
        "orders": [],
        "count": 0
    },
    "igxe_sell": {
        "price": null,
        "orders": [],
        "count": 0
    },
    "metrics": {
        "steam_buy_price": 3.4782608695652177,
        "steam_sell_price": 5.4,
        "steam_safe_buy_price": 3.4782608695652177,
        "steam_median_sale_price": 4.3652173913043475,
        "igxe_price": null,
        "igxe_buy_ratio": 255,
        "igxe_sell_ratio": 255,
        "igxe_safe_buy_ratio": 255,
        "igxe_median_sale_ratio": 255,
        "eco_price": 3.49,
        "eco_buy_ratio": 1.003375,
        "eco_sell_ratio": 0.6462962962962963,
        "eco_safe_buy_ratio": 1.003375,
        "eco_median_sale_ratio": 0.7995019920318727,
        "uuyp_price": 2.8,
        "uuyp_buy_ratio": 0.8049999999999998,
        "uuyp_sell_ratio": 0.5185185185185185,
        "uuyp_safe_buy_ratio": 0.8049999999999998,
        "uuyp_median_sale_ratio": 0.6414342629482072,
        "c5_price": null,
        "c5_buy_ratio": 255,
        "c5_sell_ratio": 255,
        "c5_safe_buy_ratio": 255,
        "c5_median_sale_ratio": 255,
        "buff_price": 2.67,
        "buff_buy_ratio": 0.7676249999999999,
        "buff_sell_ratio": 0.4944444444444444,
        "buff_safe_buy_ratio": 0.7676249999999999,
        "buff_median_sale_ratio": 0.6116533864541833
    },
    "steam_order": {
        "buy_order_count": 14676,
        "buy_orders": [
            [
                4.0,
                160
            ],
            [
                3.97,
                1
            ],
            [
                3.94,
                1
            ],
            [
                3.92,
                182
            ],
            [
                3.83,
                79
            ],
            [
                3.74,
                14253
            ]
        ],
        "buy_price": 4.0,
        "safe_buy_price": 4.0,
        "sell_order_count": 565,
        "sell_orders": [
            [
                6.21,
                14
            ],
            [
                6.23,
                1
            ],
            [
                6.24,
                1
            ],
            [
                6.26,
                9
            ],
            [
                6.28,
                1
            ],
            [
                6.3,
                539
            ]
        ],
        "sell_price": 6.21
    },
    "steam_volume": {
        "volume": 683,
        "lowest_price": 5.07,
        "median_price": 5.02
    },
    "update_time": 1761450007,
    "uuyp_buy": {
        "price": 1.3,
        "orders": [
            1.3,
            1.0,
            1.0,
            1.0,
            0.7,
            0.6
        ],
        "quantities": [
            8,
            100,
            22,
            30,
            1,
            1
        ],
        "count": 162,
        "update_time": 1761447908
    },
    "uuyp_sell": {
        "price": 2.8,
        "orders": [
            2.8,
            2.8,
            2.8,
            2.8,
            2.8,
            2.82,
            2.82,
            2.83,
            2.85,
            2.86
        ],
        "count": 500
    },
    "weighted_ratio": 0.6856708333333332,
    "next_update": 1761457207
}
```

* 我需要你完成一个脚本，实现数据的图形化。（注意：我只需要cs2，即appid为730的数据）。同cn_name物品，所有物体算平均、最高、最低画折线图体现价格走向（类似于散点连接）。所有问题的最高、最低、中位数的线段需要比各个物体线段粗一些。
* 当然，你可以增加一些可能有用数据统计图片的输出。
* 脚本配置在.env文件。需配置数据来源地址、处理数据缓存地址（处理数据比较大，允许对处理结果进行缓存，并在中断之前缓存的地方开始，默认./cache/）、数据处理图片输出地址(默认./output/)，处理数据最大线程(默认16)。
```bash
❯ ls crawl-SteamTradingSiteTracker/output/ | head -n 5 #数据来源
2024-02-13-00-15.json
2024-02-13-12-15.json
2024-02-14-00-15.json
```
