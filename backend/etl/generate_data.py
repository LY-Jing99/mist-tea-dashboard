from __future__ import annotations

import argparse
import hashlib
import math
import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import yaml
from app.db.connection import connect
from app.db.init_db import init_db

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = PROJECT_ROOT / "data" / "mist_tea.db"
CONFIG_PATH = Path(__file__).with_name("config.yaml")

REGIONS = [
    {
        "code": "R01",
        "name": "华东",
        "manager": "华东区域经理",
        "cities": ["上海", "杭州", "南京"],
        "branches": ["上海分公司", "杭州分公司", "南京分公司"],
        "rent_rate": 0.145,
        "labor_rate": 0.225,
    },
    {
        "code": "R02",
        "name": "华南",
        "manager": "华南区域经理",
        "cities": ["广州", "深圳", "厦门"],
        "branches": ["广州分公司", "深圳分公司"],
        "rent_rate": 0.135,
        "labor_rate": 0.215,
    },
    {
        "code": "R03",
        "name": "华北",
        "manager": "华北区域经理",
        "cities": ["北京", "天津", "济南"],
        "branches": ["北京分公司", "天津分公司"],
        "rent_rate": 0.15,
        "labor_rate": 0.23,
    },
    {
        "code": "R04",
        "name": "西南",
        "manager": "西南区域经理",
        "cities": ["成都", "重庆", "昆明"],
        "branches": ["成都分公司", "重庆分公司"],
        "rent_rate": 0.115,
        "labor_rate": 0.195,
    },
    {
        "code": "R05",
        "name": "华中",
        "manager": "华中区域经理",
        "cities": ["武汉", "长沙", "郑州"],
        "branches": ["武汉分公司", "长沙分公司"],
        "rent_rate": 0.12,
        "labor_rate": 0.20,
    },
]

FORMATS = ["MALL", "STREET", "COMMUNITY", "TRANSPORT"]
FORMAT_LABELS = {
    "MALL": "商场店",
    "STREET": "街边店",
    "COMMUNITY": "社区店",
    "TRANSPORT": "交通店",
}
FORMAT_FACTOR = {
    "MALL": 1.15,
    "STREET": 1.05,
    "COMMUNITY": 0.9,
    "TRANSPORT": 1.1,
}

HOLIDAYS = {
    (1, 1): "元旦",
    (5, 1): "劳动节",
    (5, 2): "劳动节",
    (5, 3): "劳动节",
    (5, 4): "劳动节",
    (5, 5): "劳动节",
    (10, 1): "国庆节",
    (10, 2): "国庆节",
    (10, 3): "国庆节",
    (10, 4): "国庆节",
    (10, 5): "国庆节",
    (10, 6): "国庆节",
    (10, 7): "国庆节",
    (12, 25): "圣诞节",
}

PRODUCT_SPECS = [
    # (name, category, type, list price yuan, season)
    ("经典珍珠奶茶", "招牌奶茶", "DRINK", 18, "ALL"),
    ("黑糖波波奶茶", "招牌奶茶", "DRINK", 21, "ALL"),
    ("芋泥波波奶茶", "招牌奶茶", "DRINK", 22, "ALL"),
    ("红豆奶茶", "招牌奶茶", "DRINK", 18, "ALL"),
    ("布丁奶茶", "招牌奶茶", "DRINK", 19, "ALL"),
    ("椰果奶茶", "招牌奶茶", "DRINK", 17, "ALL"),
    ("抹茶奶茶", "招牌奶茶", "DRINK", 21, "ALL"),
    ("巧克力奶茶", "招牌奶茶", "DRINK", 20, "ALL"),
    ("燕麦奶茶", "招牌奶茶", "DRINK", 22, "ALL"),
    ("桂花奶茶", "招牌奶茶", "DRINK", 20, "AUTUMN"),
    ("满杯橙橙", "鲜果茶", "DRINK", 22, "ALL"),
    ("多肉葡萄", "鲜果茶", "DRINK", 26, "SUMMER"),
    ("杨枝甘露", "鲜果茶", "DRINK", 25, "SUMMER"),
    ("草莓啵啵", "鲜果茶", "DRINK", 24, "SPRING"),
    ("芒果冰沙", "鲜果茶", "DRINK", 24, "SUMMER"),
    ("西瓜啵啵", "鲜果茶", "DRINK", 22, "SUMMER"),
    ("柠檬茶", "鲜果茶", "DRINK", 18, "SUMMER"),
    ("百香果茶", "鲜果茶", "DRINK", 19, "SUMMER"),
    ("桃桃乌龙", "鲜果茶", "DRINK", 23, "SUMMER"),
    ("青提茉莉", "鲜果茶", "DRINK", 25, "SUMMER"),
    ("茉莉绿茶", "纯茶", "DRINK", 12, "ALL"),
    ("四季春", "纯茶", "DRINK", 13, "ALL"),
    ("乌龙茶", "纯茶", "DRINK", 13, "ALL"),
    ("红茶", "纯茶", "DRINK", 12, "ALL"),
    ("白茶", "纯茶", "DRINK", 15, "ALL"),
    ("普洱", "纯茶", "DRINK", 16, "ALL"),
    ("生椰拿铁", "咖啡", "DRINK", 25, "ALL"),
    ("厚乳拿铁", "咖啡", "DRINK", 24, "ALL"),
    ("美式", "咖啡", "DRINK", 18, "ALL"),
    ("拿铁", "咖啡", "DRINK", 21, "ALL"),
    ("摩卡", "咖啡", "DRINK", 23, "ALL"),
    ("焦糖玛奇朵", "咖啡", "DRINK", 24, "ALL"),
    ("芝士奶盖茶", "奶盖", "DRINK", 22, "ALL"),
    ("海盐奶盖", "奶盖", "DRINK", 21, "ALL"),
    ("抹茶奶盖", "奶盖", "DRINK", 23, "ALL"),
    ("草莓奶盖", "奶盖", "DRINK", 24, "SPRING"),
    ("芋泥奶盖", "奶盖", "DRINK", 23, "AUTUMN"),
    ("春樱莓莓", "季节限定", "DRINK", 26, "SPRING"),
    ("夏日杨梅", "季节限定", "DRINK", 27, "SUMMER"),
    ("秋柿桂花", "季节限定", "DRINK", 25, "AUTUMN"),
    ("冬日姜奶", "季节限定", "DRINK", 24, "WINTER"),
    ("圣诞可可", "季节限定", "DRINK", 26, "WINTER"),
    ("新年红柚", "季节限定", "DRINK", 27, "WINTER"),
    ("珍珠", "小料", "TOPPING", 3, "ALL"),
    ("椰果", "小料", "TOPPING", 3, "ALL"),
    ("芋圆", "小料", "TOPPING", 5, "ALL"),
    ("奶盖", "小料", "TOPPING", 6, "ALL"),
    ("可颂", "烘焙", "SNACK", 12, "ALL"),
    ("蛋挞", "烘焙", "SNACK", 8, "ALL"),
    ("芝士蛋糕", "烘焙", "SNACK", 15, "ALL"),
]

CHANNEL_NAMES = {1: "堂食", 2: "自取", 3: "外卖"}
CHANNEL_CODES = {1: "DINE_IN", 2: "PICKUP", 3: "DELIVERY"}


@dataclass(frozen=True)
class Store:
    store_id: int
    region_id: int
    branch_id: int
    ownership_type: str
    city: str
    district: str
    store_format: str
    area_sqm: float
    seat_count: int
    open_date: date
    close_date: date | None
    status: str
    franchisee_name: str | None
    contract_no: str | None
    contract_start: date | None
    contract_end: date | None
    royalty_rate: float
    supply_markup_rate: float
    initial_fee_cents: int
    traffic: float
    aov_factor: float
    rent_rate: float
    labor_rate: float
    delivery_share: float
    member_share: float
    decline: float


@dataclass(frozen=True)
class Product:
    product_id: int
    product_type: str
    category: str
    list_price_cents: int
    standard_cost_cents: int
    season: str
    popularity: float


@dataclass(frozen=True)
class Customer:
    customer_id: int
    member_level: str
    activity: float
    register_date: date


@dataclass(frozen=True)
class Campaign:
    campaign_id: int
    start_date: date
    end_date: date
    campaign_type: str
    cost_bearer: str
    channel_scope: str
    discount_rate: float
    lift: float


@dataclass
class OrderItemDraft:
    order_item_id: int
    product: Product
    quantity: int
    unit_price_cents: int
    discount_amount_cents: int
    unit_cost_cents: int

    @property
    def net_amount_cents(self) -> int:
        return self.quantity * self.unit_price_cents - self.discount_amount_cents


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate MIST TEA P3 simulation data.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--orders", type=int, default=None, help="Override order_count.")
    parser.add_argument("--seed", type=int, default=None, help="Override random seed.")
    parser.add_argument("--reset", action="store_true", help="Delete existing data first.")
    return parser.parse_args()


def load_config(args: argparse.Namespace) -> dict:
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    if args.orders is not None:
        config["order_count"] = int(args.orders)
    if args.seed is not None:
        config["seed"] = int(args.seed)
    config["start_date"] = date.fromisoformat(str(config["start_date"]))
    config["end_date"] = date.fromisoformat(str(config["end_date"]))
    return config


def iso(day: date) -> str:
    return day.isoformat()


def ts(day: date, hour: int, minute: int) -> str:
    return f"{day.isoformat()}T{hour:02d}:{minute:02d}:00+08:00"


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


BUSINESS_TRIGGERS = [
    "trg_order_items_ai",
    "trg_order_items_au",
    "trg_order_items_ad",
    "trg_payments_ai",
    "trg_payments_au",
    "trg_payments_ad",
    "trg_refunds_ai",
    "trg_refunds_au",
    "trg_refunds_ad",
    "trg_orders_store_open_bi",
    "trg_orders_store_open_bu",
    "trg_orders_ownership_bi",
    "trg_orders_ownership_bu",
    "trg_order_items_order_id_immutable",
    "trg_payments_order_id_immutable",
    "trg_refunds_order_id_immutable",
]


def drop_business_triggers(conn: sqlite3.Connection) -> None:
    for name in BUSINESS_TRIGGERS:
        conn.execute(f"DROP TRIGGER IF EXISTS {name}")
    conn.commit()


def reset_data(conn: sqlite3.Connection) -> None:
    # Neutralise order status first so order-level CHECK constraints
    # (e.g. REFUNDED => net_sales = 0) do not fire while child rows are being
    # removed and the header-total triggers recompute the amounts.
    conn.execute(
        "UPDATE fact_orders SET status = 'CANCELLED', cancel_reason = 'data reset'"
    )

    # Remove children before parents, and refunds before payments/items, so the
    # generated columns stay non-negative during the intermediate states.
    for table in [
        "fact_coupon_usage",
        "fact_refunds",
        "fact_payments",
        "fact_order_items",
        "fact_orders",
        "fact_budget",
        "fact_store_expenses",
        "dim_campaign",
        "dim_customer",
        "dim_product",
        "dim_channel",
        "dim_store",
        "dim_branch",
        "dim_region",
        "dim_date",
    ]:
        conn.execute(f"DELETE FROM {table}")
    conn.execute(
        "UPDATE app_meta SET value = 'GENERATING', updated_at = ? WHERE key = 'data_status'",
        (utc_now(),),
    )
    conn.commit()


def insert_date_dimension(conn: sqlite3.Connection, start: date, end: date) -> None:
    rows = []
    current = start
    while current <= end:
        month = current.month
        holiday_name = HOLIDAYS.get((month, current.day))
        if current == date(2026, 2, 17):
            holiday_name = "春节"
        elif current in {date(2026, 2, 18), date(2026, 2, 19), date(2026, 2, 20), date(2026, 2, 21)}:
            holiday_name = "春节"
        rows.append(
            (
                iso(current),
                current.year,
                (month - 1) // 3 + 1,
                month,
                current.day,
                current.strftime("%Y-%m"),
                current.isocalendar().week,
                current.isoweekday(),
                1 if current.isoweekday() >= 6 else 0,
                1 if holiday_name else 0,
                holiday_name,
            )
        )
        current += timedelta(days=1)
    conn.executemany(
        """
        INSERT INTO dim_date
        (date_key, year, quarter, month, day, month_key, week_of_year,
         weekday, is_weekend, is_holiday, holiday_name)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()


def build_regions_and_branches(conn: sqlite3.Connection, rng: np.random.Generator) -> list[list[int]]:
    region_branch_ids: list[list[int]] = []
    branch_id = 1
    for region_id, region in enumerate(REGIONS, start=1):
        conn.execute(
            """
            INSERT INTO dim_region (region_id, region_code, region_name, manager_name)
            VALUES (?, ?, ?, ?)
            """,
            (region_id, region["code"], region["name"], region["manager"]),
        )
        ids = []
        for branch_name in region["branches"]:
            conn.execute(
                """
                INSERT INTO dim_branch (branch_id, branch_code, branch_name, region_id, manager_name)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    branch_id,
                    f"B{branch_id:02d}",
                    branch_name,
                    region_id,
                    f"{branch_name}负责人",
                ),
            )
            ids.append(branch_id)
            branch_id += 1
        region_branch_ids.append(ids)
    conn.commit()
    return region_branch_ids


def build_stores(
    conn: sqlite3.Connection,
    rng: np.random.Generator,
    region_branch_ids: list[list[int]],
    count: int,
    direct_count: int,
    franchise_count: int,
) -> list[Store]:
    if direct_count + franchise_count != count:
        raise ValueError("direct_count + franchise_count must equal store_count")
    if count % len(REGIONS) != 0:
        raise ValueError("store_count must be divisible by 5 for this simulation")

    stores: list[Store] = []
    per_region = count // len(REGIONS)
    direct_per_region = direct_count // len(REGIONS)
    franchise_per_region = franchise_count // len(REGIONS)

    open_dates: list[date] = []
    for _ in range(int(count * 0.85)):
        start = date(2022, 1, 1)
        end = date(2025, 12, 31)
        open_dates.append(start + timedelta(days=int(rng.integers(0, (end - start).days + 1))))
    for _ in range(count - len(open_dates)):
        start = date(2026, 1, 1)
        end = date(2026, 9, 30)
        open_dates.append(start + timedelta(days=int(rng.integers(0, (end - start).days + 1))))
    rng.shuffle(open_dates)
    open_index = 0

    closed_indices = set(
        int(i) for i in rng.choice(np.arange(count), size=2, replace=False)
    )

    store_id = 1
    for region_idx, region in enumerate(REGIONS):
        ownerships = ["DIRECT"] * direct_per_region + ["FRANCHISE"] * franchise_per_region
        rng.shuffle(ownerships)
        for j in range(per_region):
            region_id = region_idx + 1
            branch_id = region_branch_ids[region_idx][j % len(region_branch_ids[region_idx])]
            city = region["cities"][j % len(region["cities"])]
            district = ["中心区", "新区", "老城区"][j % 3]
            store_format = str(rng.choice(FORMATS, p=[0.34, 0.30, 0.28, 0.08]))
            area_sqm = round(float(rng.uniform(28, 90)), 1)
            seat_count = int(rng.integers(0, 31))
            open_date = open_dates[open_index]
            open_index += 1
            close_date = None
            status = "ACTIVE"
            if store_id - 1 in closed_indices and open_date < date(2025, 6, 1):
                close_date = date(2026, 6, 30) if (store_id % 2 == 0) else date(2026, 9, 30)
                status = "CLOSED"

            ownership = ownerships[j]
            franchisee_name = None
            contract_no = None
            contract_start = None
            contract_end = None
            royalty_rate = 0.0
            supply_markup = 0.0
            initial_fee_cents = 0
            if ownership == "FRANCHISE":
                franchisee_name = f"{city}加盟商{region_idx + 1}{j + 1:02d}"
                contract_no = f"FC{region_id:02d}{store_id:04d}"
                contract_start = open_date
                contract_end = date(2028, 12, 31)
                royalty_rate = round(float(rng.uniform(0.05, 0.07)), 4)
                supply_markup = round(float(rng.uniform(0.08, 0.12)), 4)
                initial_fee_cents = int(rng.integers(8_000_000, 12_000_001))

            traffic = float(rng.lognormal(0.0, 0.25))
            aov_factor = float(rng.uniform(0.90, 1.15))
            rent_rate = max(0.08, region["rent_rate"] + (area_sqm - 50) / 500 + float(rng.normal(0, 0.008)))
            labor_rate = max(0.16, region["labor_rate"] + float(rng.normal(0, 0.01)))
            delivery_share = float(rng.uniform(0.16, 0.34))
            member_share = float(rng.uniform(0.52, 0.70))
            decline = float(rng.uniform(-0.12, 0.12))

            store = Store(
                store_id=store_id,
                region_id=region_id,
                branch_id=branch_id,
                ownership_type=ownership,
                city=city,
                district=district,
                store_format=store_format,
                area_sqm=area_sqm,
                seat_count=seat_count,
                open_date=open_date,
                close_date=close_date,
                status=status,
                franchisee_name=franchisee_name,
                contract_no=contract_no,
                contract_start=contract_start,
                contract_end=contract_end,
                royalty_rate=royalty_rate,
                supply_markup_rate=supply_markup,
                initial_fee_cents=initial_fee_cents,
                traffic=traffic,
                aov_factor=aov_factor,
                rent_rate=rent_rate,
                labor_rate=labor_rate,
                delivery_share=delivery_share,
                member_share=member_share,
                decline=decline,
            )
            stores.append(store)
            store_id += 1

    rows = []
    for s in stores:
        rows.append(
            (
                s.store_id,
                f"S{s.store_id:03d}",
                f"{s.city}{FORMAT_LABELS[s.store_format]}{s.store_id:03d}",
                s.ownership_type,
                s.region_id,
                s.branch_id,
                s.city,
                s.district,
                f"{s.city}{s.district}模拟路{s.store_id}号",
                s.store_format,
                s.area_sqm,
                s.seat_count,
                iso(s.open_date),
                iso(s.close_date) if s.close_date else None,
                s.status,
                s.franchisee_name,
                s.contract_no,
                iso(s.contract_start) if s.contract_start else None,
                iso(s.contract_end) if s.contract_end else None,
                s.royalty_rate,
                s.supply_markup_rate,
                s.initial_fee_cents,
            )
        )
    conn.executemany(
        """
        INSERT INTO dim_store
        (store_id, store_code, store_name, ownership_type, region_id, branch_id,
         city, district, address, store_format, area_sqm, seat_count, open_date,
         close_date, status, franchisee_name, franchise_contract_no,
         franchise_contract_start, franchise_contract_end, royalty_rate,
         supply_markup_rate, initial_fee_cents)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return stores


def build_products(conn: sqlite3.Connection, rng: np.random.Generator) -> list[Product]:
    products: list[Product] = []
    for i, (name, category, product_type, price_yuan, season) in enumerate(PRODUCT_SPECS, start=1):
        price_cents = price_yuan * 100
        cost_cents = int(round(price_cents * float(rng.uniform(0.34, 0.46)) / 10) * 10)
        cost_cents = min(cost_cents, price_cents - 100)
        popularity = float(rng.lognormal(0.0, 0.28))
        if category == "季节限定":
            popularity *= 1.25
        if product_type in {"TOPPING", "SNACK"}:
            popularity *= 0.55
        launch = date(2026, 1, 15) + timedelta(days=(i % 10) * 12) if season != "ALL" else date(2024, 1, 1)
        status = "SEASONAL" if season != "ALL" else "ACTIVE"
        products.append(
            Product(
                product_id=i,
                product_type=product_type,
                category=category,
                list_price_cents=price_cents,
                standard_cost_cents=cost_cents,
                season=season,
                popularity=popularity,
            )
        )
        conn.execute(
            """
            INSERT INTO dim_product
            (product_id, sku, product_name, category, product_type,
             list_price_cents, standard_cost_cents, launch_date, status, season)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                i,
                f"SKU{i:03d}",
                name,
                category,
                product_type,
                price_cents,
                cost_cents,
                iso(launch),
                status,
                season,
            ),
        )
    conn.execute(
        """
        INSERT INTO dim_channel
        (channel_id, channel_code, channel_name, commission_rate, is_delivery)
        VALUES
        (1, 'DINE_IN', '堂食', 0, 0),
        (2, 'PICKUP', '自取', 0, 0),
        (3, 'DELIVERY', '外卖', 0.20, 1)
        """
    )
    conn.commit()
    return products


def build_customers(
    conn: sqlite3.Connection,
    rng: np.random.Generator,
    stores: list[Store],
    count: int,
) -> list[Customer]:
    levels = ["BRONZE", "SILVER", "GOLD", "PLATINUM"]
    level_probs = [0.50, 0.30, 0.15, 0.05]
    level_activity = {"BRONZE": 1.0, "SILVER": 1.4, "GOLD": 2.0, "PLATINUM": 3.0}
    customers: list[Customer] = []
    rows = []
    start_2024 = date(2024, 1, 1)
    start_2026 = date(2026, 1, 1)
    end_2026 = date(2026, 12, 31)

    for customer_id in range(1, count + 1):
        if rng.random() < 0.60:
            day = start_2024 + timedelta(days=int(rng.integers(0, (date(2025, 12, 31) - start_2024).days + 1)))
        else:
            day = start_2026 + timedelta(days=int(rng.integers(0, (end_2026 - start_2026).days + 1)))
        level = str(rng.choice(levels, p=level_probs))
        birth_year = int(rng.integers(1980, 2006))
        birth_month = int(rng.integers(1, 13))
        birth_day = int(rng.integers(1, 29))
        birth = date(birth_year, birth_month, birth_day)
        if birth > day:
            birth = date(1995, 1, 1)

        eligible_stores = [s.store_id for s in stores if s.open_date <= day]
        register_store_id = int(rng.choice(eligible_stores)) if eligible_stores else 1
        register_channel_id = int(rng.choice([1, 2, 3], p=[0.25, 0.50, 0.25]))
        phone_tail = int(rng.integers(0, 10000))
        phone_masked = f"1{rng.integers(3, 10)}****{phone_tail:04d}"
        phone_hash = hashlib.sha256(f"customer-{customer_id}-{day.isoformat()}".encode()).hexdigest()
        status = "ACTIVE" if rng.random() < 0.95 else "INACTIVE"
        points = int(rng.integers(0, 5001))
        activity = float(rng.lognormal(0.0, 0.55)) * level_activity[level]
        customers.append(
            Customer(
                customer_id=customer_id,
                member_level=level,
                activity=activity,
                register_date=day,
            )
        )
        rows.append(
            (
                customer_id,
                f"C{customer_id:06d}",
                f"会员{customer_id:06d}",
                str(rng.choice(["M", "F", "U"], p=[0.42, 0.55, 0.03])),
                iso(birth),
                phone_masked,
                phone_hash,
                iso(day),
                register_store_id,
                register_channel_id,
                level,
                points,
                status,
            )
        )

    conn.executemany(
        """
        INSERT INTO dim_customer
        (customer_id, customer_no, nickname, gender, birth_date, phone_masked,
         phone_hash, register_date, register_store_id, register_channel_id,
         member_level, points, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return customers


def build_campaigns(
    conn: sqlite3.Connection,
    rng: np.random.Generator,
    start: date,
    end: date,
    count: int,
) -> list[Campaign]:
    types = ["DISCOUNT", "COUPON", "NEW_PRODUCT", "MEMBER_DAY", "DOUBLE_POINTS"]
    campaigns: list[Campaign] = []
    rows = []
    for campaign_id in range(1, count + 1):
        campaign_type = str(rng.choice(types, p=[0.30, 0.30, 0.18, 0.15, 0.07]))
        duration = int(rng.integers(3, 15))
        start_day = start + timedelta(days=int(rng.integers(0, max(1, (end - start).days - duration))))
        end_day = start_day + timedelta(days=duration - 1)
        discount = 0.0
        if campaign_type in {"DISCOUNT", "COUPON", "MEMBER_DAY"}:
            discount = float(rng.uniform(0.05, 0.18))
        lift = float(rng.uniform(1.05, 1.30))
        cost_bearer = str(rng.choice(["BRAND", "FRANCHISE", "SHARED"], p=[0.55, 0.20, 0.25]))
        channel_scope = str(rng.choice(["ALL", "DINE_IN", "PICKUP", "DELIVERY"], p=[0.60, 0.12, 0.18, 0.10]))
        budget = int(rng.integers(20_000, 120_001))
        campaigns.append(
            Campaign(
                campaign_id=campaign_id,
                start_date=start_day,
                end_date=end_day,
                campaign_type=campaign_type,
                cost_bearer=cost_bearer,
                channel_scope=channel_scope,
                discount_rate=discount,
                lift=lift,
            )
        )
        rows.append(
            (
                campaign_id,
                f"CP{campaign_id:03d}",
                f"2026营销活动{campaign_id:02d}",
                campaign_type,
                iso(start_day),
                iso(end_day),
                budget,
                cost_bearer,
                channel_scope,
                None,
                "FINISHED",
            )
        )
    conn.executemany(
        """
        INSERT INTO dim_campaign
        (campaign_id, campaign_code, campaign_name, campaign_type, start_date,
         end_date, budget_cents, cost_bearer, channel_scope, target_level, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return campaigns


def month_product_weights(products: list[Product]) -> np.ndarray:
    weights = np.zeros((12, len(products)), dtype=float)
    for idx, product in enumerate(products):
        for month in range(1, 13):
            weight = product.popularity
            if product.category == "鲜果茶":
                weight *= [1.2, 1.2, 1.3, 1.5, 1.8, 2.0, 2.0, 1.8, 1.4, 1.1, 1.0, 0.9][month - 1]
            elif product.category == "招牌奶茶":
                weight *= [1.2, 1.1, 1.0, 0.9, 0.9, 0.8, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3][month - 1]
            elif product.category == "季节限定":
                weight *= 1.3
            if product.season != "ALL":
                season = product.season
                if season == "SPRING":
                    active = month in (3, 4, 5)
                elif season == "SUMMER":
                    active = month in (6, 7, 8)
                elif season == "AUTUMN":
                    active = month in (9, 10, 11)
                else:
                    active = month in (12, 1, 2)
                if not active:
                    weight = 0.0
            weights[month - 1, idx] = max(weight, 0.0)
    return weights


def choose_products(
    rng: np.random.Generator,
    products: list[Product],
    month_weights: np.ndarray,
    month: int,
) -> list[Product]:
    weights = month_weights[month - 1].copy()
    drink_mask = np.array([p.product_type == "DRINK" for p in products])
    drink_weights = weights * drink_mask
    if drink_weights.sum() <= 0:
        drink_weights = drink_mask.astype(float)
    drink_weights = drink_weights / drink_weights.sum()
    first_idx = int(rng.choice(len(products), p=drink_weights))
    selected = [first_idx]

    n_items = int(rng.choice([1, 2, 3], p=[0.55, 0.35, 0.10]))
    if n_items > len(products):
        n_items = len(products)
    remaining = weights.copy()
    remaining[selected] = 0
    if remaining.sum() <= 0:
        remaining = np.ones(len(products))
    remaining = remaining / remaining.sum()
    while len(selected) < n_items:
        idx = int(rng.choice(len(products), p=remaining))
        if idx in selected:
            break
        selected.append(idx)
        remaining[idx] = 0
        if remaining.sum() <= 0:
            break
        remaining = remaining / remaining.sum()
    return [products[i] for i in selected]


def active_campaigns(campaigns: list[Campaign], day: date) -> list[Campaign]:
    return [c for c in campaigns if c.start_date <= day <= c.end_date]


def allocate_discount(item_grosses: list[int], discount: int) -> list[int]:
    total = sum(item_grosses)
    if total <= 0 or discount <= 0:
        return [0] * len(item_grosses)
    allocated = [int(discount * gross / total) for gross in item_grosses]
    remainder = discount - sum(allocated)
    allocated[-1] += remainder
    return allocated


def compute_item_refunds(
    items: list[OrderItemDraft],
    refund_amount: int,
) -> list[tuple[int, int]]:
    """Allocate a refund across item lines; returns (refund_qty, refund_amount)."""
    remaining = refund_amount
    result: list[tuple[int, int]] = []
    for item in items:
        if remaining <= 0:
            result.append((0, 0))
            continue
        cap = item.net_amount_cents
        if cap <= 0:
            result.append((0, 0))
            continue
        take = min(cap, remaining)
        qty = item.quantity if take == cap else min(
            item.quantity,
            max(1, math.ceil(take / max(1, item.unit_price_cents))),
        )
        result.append((qty, take))
        remaining -= take
    return result


def generate_orders(
    conn: sqlite3.Connection,
    rng: np.random.Generator,
    config: dict,
    stores: list[Store],
    products: list[Product],
    customers: list[Customer],
    campaigns: list[Campaign],
) -> None:
    start: date = config["start_date"]
    end: date = config["end_date"]
    order_count: int = int(config["order_count"])
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]

    month_factor = {1: 0.86, 2: 0.85, 3: 0.92, 4: 0.98, 5: 1.02, 6: 1.12,
                    7: 1.25, 8: 1.25, 9: 1.10, 10: 1.08, 11: 0.95, 12: 0.90}
    weekday_factor = {1: 0.90, 2: 0.88, 3: 0.92, 4: 0.96, 5: 1.06, 6: 1.22, 7: 1.15}
    campaigns_by_day = {day: active_campaigns(campaigns, day) for day in days}
    month_weights = month_product_weights(products)

    day_weights = []
    for day in days:
        weight = month_factor[day.month] * weekday_factor[day.isoweekday()]
        if day in HOLIDAYS or day in {date(2026, 2, 17), date(2026, 2, 18), date(2026, 2, 19), date(2026, 2, 20), date(2026, 2, 21)}:
            weight *= 1.20
        active = campaigns_by_day[day]
        if active:
            weight *= 1.0 + (sum(c.lift for c in active) / len(active) - 1.0) * 0.6
        weight *= float(rng.uniform(0.90, 1.10))
        day_weights.append(weight)
    day_probs = np.array(day_weights) / sum(day_weights)
    day_counts = rng.multinomial(order_count, day_probs)

    customer_weights = np.array([c.activity for c in customers], dtype=float)
    customer_weights = customer_weights / customer_weights.sum()
    member_pool = rng.choice(
        np.array([c.customer_id for c in customers]),
        size=order_count,
        p=customer_weights,
    )
    level_by_customer = {c.customer_id: c.member_level for c in customers}

    order_id = 0
    order_item_id = 0
    payment_id = 0
    refund_id = 0
    batch_count = 0
    flush_every = 20_000

    order_batch: list[tuple] = []
    item_batch: list[tuple] = []
    payment_batch: list[tuple] = []
    refund_batch: list[tuple] = []

    def flush() -> None:
        if order_batch:
            conn.executemany(
                """
                INSERT INTO fact_orders
                (order_id, order_no, store_id, customer_id, channel_id,
                 campaign_id, order_date_key, order_ts, ownership_type,
                 royalty_rate_applied, status, gross_amount_cents,
                 discount_amount_cents, net_amount_cents, paid_amount_cents,
                 refund_amount_cents, delivery_fee_cents, packaging_fee_cents,
                 platform_commission_cents, item_count, total_qty, cancel_reason)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                order_batch,
            )
            conn.executemany(
                """
                INSERT INTO fact_order_items
                (order_item_id, order_id, product_id, quantity, unit_price_cents,
                 discount_amount_cents, unit_cost_cents, refund_qty, refund_amount_cents)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                item_batch,
            )
            conn.executemany(
                """
                INSERT INTO fact_payments
                (payment_id, order_id, payment_no, payment_method,
                 payment_status, amount_cents, paid_at, payment_date_key)
                VALUES (?, ?, ?, ?, 'SUCCESS', ?, ?, ?)
                """,
                payment_batch,
            )
            conn.executemany(
                """
                INSERT INTO fact_refunds
                (refund_id, order_id, payment_id, refund_no, refund_amount_cents,
                 refund_reason, refund_status, refunded_at, refund_date_key, cost_bearer)
                VALUES (?, ?, ?, ?, ?, ?, 'SUCCESS', ?, ?, ?)
                """,
                refund_batch,
            )
            conn.commit()
        order_batch.clear()
        item_batch.clear()
        payment_batch.clear()
        refund_batch.clear()

    for day, day_count in zip(days, day_counts):
        if day_count <= 0:
            continue
        active_stores = [
            s for s in stores
            if s.open_date <= day and (s.close_date is None or day <= s.close_date)
        ]
        if not active_stores:
            continue

        store_weights = []
        for s in active_stores:
            ramp = min(1.0, 0.25 + max(0, (day - s.open_date).days) / 90.0)
            month_progress = (day.month - 1) / 11.0
            weight = (
                s.traffic
                * FORMAT_FACTOR[s.store_format]
                * ramp
                * (1.0 + s.decline * month_progress)
            )
            store_weights.append(max(weight, 0.01))
        store_probs = np.array(store_weights) / sum(store_weights)
        store_counts = rng.multinomial(int(day_count), store_probs)

        for store, store_count in zip(active_stores, store_counts):
            if store_count <= 0:
                continue
            delivery = store.delivery_share
            dine = (1.0 - delivery) * 0.45
            pickup = (1.0 - delivery) * 0.55
            channel_probs = [dine, pickup, delivery]

            for _ in range(int(store_count)):
                order_id += 1
                order_index = order_id - 1
                channel_id = int(rng.choice([1, 2, 3], p=channel_probs))
                is_member = rng.random() < store.member_share
                customer_id = int(member_pool[order_index]) if is_member else None
                member_level = level_by_customer.get(customer_id) if customer_id else None

                active = campaigns_by_day[day]
                campaign: Campaign | None = None
                if active and rng.random() < 0.18:
                    candidate = active[int(rng.integers(0, len(active)))]
                    if candidate.channel_scope == "ALL" or candidate.channel_scope == CHANNEL_CODES[channel_id]:
                        campaign = candidate

                chosen_products = choose_products(rng, products, month_weights, day.month)
                item_drafts: list[OrderItemDraft] = []
                for product in chosen_products:
                    order_item_id += 1
                    quantity = 1
                    if product.product_type == "DRINK":
                        quantity = 1 if rng.random() < 0.70 else 2
                    unit_price = max(
                        50,
                        int(round(product.list_price_cents * store.aov_factor / 10) * 10),
                    )
                    item_drafts.append(
                        OrderItemDraft(
                            order_item_id=order_item_id,
                            product=product,
                            quantity=quantity,
                            unit_price_cents=unit_price,
                            discount_amount_cents=0,
                            unit_cost_cents=product.standard_cost_cents,
                        )
                    )

                gross = sum(item.quantity * item.unit_price_cents for item in item_drafts)
                discount_rate = campaign.discount_rate if campaign else 0.0
                if member_level == "GOLD":
                    discount_rate += 0.03
                elif member_level == "PLATINUM":
                    discount_rate += 0.05
                discount_rate = min(discount_rate, 0.25)
                discount = int(round(gross * discount_rate))
                discount = min(discount, max(0, gross - 100))
                discounts = allocate_discount(
                    [item.quantity * item.unit_price_cents for item in item_drafts],
                    discount,
                )
                for item, item_discount in zip(item_drafts, discounts):
                    item.discount_amount_cents = item_discount
                net = gross - discount

                roll = rng.random()
                if roll < 0.010:
                    final_status = "CANCELLED"
                    cancel_reason = "顾客取消"
                    refund_amount = 0
                elif roll < 0.020:
                    final_status = "PAYMENT_FAILED"
                    cancel_reason = None
                    refund_amount = 0
                elif roll < 0.035:
                    final_status = "PARTIAL_REFUND"
                    cancel_reason = None
                    refund_amount = max(100, int(round(net * float(rng.uniform(0.20, 0.65)))))
                    refund_amount = min(refund_amount, net)
                elif roll < 0.040:
                    final_status = "REFUNDED"
                    cancel_reason = None
                    refund_amount = net
                else:
                    final_status = "COMPLETED" if rng.random() < 0.62 else "PAID"
                    cancel_reason = None
                    refund_amount = 0

                valid = final_status not in {"CANCELLED", "PAYMENT_FAILED"}
                paid = net if valid else 0
                item_refunds = compute_item_refunds(item_drafts, refund_amount)

                hour = int(rng.integers(9, 22))
                minute = int(rng.integers(0, 60))
                order_ts = ts(day, hour, minute)
                platform_commission = int(round(net * 0.20)) if channel_id == 3 else 0
                packaging_fee = 0 if channel_id == 1 else int(rng.integers(100, 301))
                delivery_fee = int(rng.integers(300, 601)) if channel_id == 3 else 0
                total_qty = sum(item.quantity for item in item_drafts)

                order_batch.append(
                    (
                        order_id,
                        f"O2026{order_id:08d}",
                        store.store_id,
                        customer_id,
                        channel_id,
                        campaign.campaign_id if campaign else None,
                        iso(day),
                        order_ts,
                        store.ownership_type,
                        store.royalty_rate if store.ownership_type == "FRANCHISE" else 0.0,
                        final_status,
                        gross,
                        discount,
                        net,
                        paid,
                        refund_amount,
                        delivery_fee,
                        packaging_fee,
                        platform_commission,
                        len(item_drafts),
                        total_qty,
                        cancel_reason,
                    )
                )
                for item, (refund_qty, refund_line_amount) in zip(item_drafts, item_refunds):
                    item_batch.append(
                        (
                            item.order_item_id,
                            order_id,
                            item.product.product_id,
                            item.quantity,
                            item.unit_price_cents,
                            item.discount_amount_cents,
                            item.unit_cost_cents,
                            refund_qty,
                            refund_line_amount,
                        )
                    )

                if valid:
                    payment_id += 1
                    payment_batch.append(
                        (
                            payment_id,
                            order_id,
                            f"P2026{payment_id:08d}",
                            str(rng.choice(["WECHAT", "ALIPAY", "CARD", "CASH"], p=[0.46, 0.36, 0.12, 0.06])),
                            net,
                            order_ts,
                            iso(day),
                        )
                    )
                    if refund_amount > 0:
                        refund_id += 1
                        refund_batch.append(
                            (
                                refund_id,
                                order_id,
                                payment_id,
                                f"R2026{refund_id:08d}",
                                refund_amount,
                                "QUALITY_ISSUE" if final_status == "PARTIAL_REFUND" and rng.random() < 0.5 else "CUSTOMER_REQUEST",
                                order_ts,
                                iso(day),
                                "BRAND" if store.ownership_type == "DIRECT" else "FRANCHISE",
                            )
                        )

                batch_count += 1
                if batch_count % flush_every == 0:
                    flush()
                    print(f"  generated {batch_count:,}/{order_count:,} orders", flush=True)

    flush()
    print(f"  orders={order_id:,} items={order_item_id:,} payments={payment_id:,} refunds={refund_id:,}")


def generate_expenses_and_budgets(
    conn: sqlite3.Connection,
    rng: np.random.Generator,
    stores: list[Store],
    start: date,
    end: date,
) -> None:
    actual_rows = conn.execute(
        """
        SELECT o.store_id, o.order_month_key AS month_key,
               COALESCE(SUM(o.net_sales_cents), 0) AS revenue_cents
        FROM fact_orders o
        WHERE o.status IN ('PAID', 'COMPLETED', 'PARTIAL_REFUND', 'REFUNDED')
        GROUP BY o.store_id, o.order_month_key
        """
    ).fetchall()
    actual = {(int(r["store_id"]), str(r["month_key"])): int(r["revenue_cents"]) for r in actual_rows}

    cogs_rows = conn.execute(
        """
        SELECT o.store_id, o.order_month_key AS month_key,
               COALESCE(SUM(i.cost_amount_cents), 0) AS cogs_cents
        FROM fact_orders o
        JOIN fact_order_items i ON i.order_id = o.order_id
        WHERE o.status IN ('PAID', 'COMPLETED', 'PARTIAL_REFUND', 'REFUNDED')
        GROUP BY o.store_id, o.order_month_key
        """
    ).fetchall()
    cogs = {(int(r["store_id"]), str(r["month_key"])): int(r["cogs_cents"]) for r in cogs_rows}

    months = []
    cursor = date(start.year, start.month, 1)
    while cursor <= end:
        months.append(cursor.strftime("%Y-%m"))
        cursor = date(cursor.year + (1 if cursor.month == 12 else 0), 1 if cursor.month == 12 else cursor.month + 1, 1)

    expense_rows = []
    budget_rows = []
    for store in stores:
        for month_key in months:
            month_start = date.fromisoformat(f"{month_key}-01")
            if store.open_date > date(month_start.year, month_start.month, 28):
                continue
            if store.close_date and store.close_date < month_start:
                continue
            revenue = actual.get((store.store_id, month_key), 0)
            if revenue <= 0:
                continue
            cogs_value = cogs.get((store.store_id, month_key), int(revenue * 0.36))
            rent = int(revenue * store.rent_rate)
            labor = int(revenue * store.labor_rate)
            utilities = int(revenue * 0.025)
            marketing = int(revenue * 0.025)
            depreciation = int(revenue * 0.035)
            other = int(revenue * 0.015)
            scope = "DIRECT_STORE" if store.ownership_type == "DIRECT" else "FRANCHISE_STORE"
            bearer = "BRAND" if store.ownership_type == "DIRECT" else "FRANCHISEE"
            for expense_type, amount in [
                ("RENT", rent),
                ("LABOR", labor),
                ("UTILITIES", utilities),
                ("MARKETING", marketing),
                ("DEPRECIATION", depreciation),
                ("OTHER", other),
            ]:
                if amount > 0:
                    expense_rows.append(
                        (
                            store.store_id,
                            month_key,
                            expense_type,
                            scope,
                            bearer,
                            amount,
                            f"{month_key} {expense_type}",
                        )
                    )
            if store.ownership_type == "FRANCHISE":
                royalty = int(revenue * store.royalty_rate)
                supply_cost = int(revenue * 0.33)
                for expense_type, amount in [("ROYALTY", royalty), ("SUPPLY_COST", supply_cost)]:
                    if amount > 0:
                        expense_rows.append(
                            (
                                store.store_id,
                                month_key,
                                expense_type,
                                "FRANCHISE_STORE",
                                "FRANCHISEE",
                                amount,
                                f"{month_key} {expense_type}",
                            )
                        )
                support = int(revenue * 0.03) + 500
                expense_rows.append(
                    (
                        None,
                        month_key,
                        "SUPPORT",
                        "FRANCHISE_SUPPORT",
                        "BRAND",
                        support,
                        f"{month_key} 加盟支持",
                    )
                )

            budget_factor = float(rng.uniform(0.88, 1.12))
            for budget_type, actual_amount in [
                ("REVENUE", revenue),
                ("COGS", cogs_value),
                ("RENT", rent),
                ("LABOR", labor),
                ("MARKETING", marketing),
                ("OTHER", other),
            ]:
                budget_rows.append(
                    (
                        store.store_id,
                        month_key,
                        budget_type,
                        scope,
                        max(0, int(actual_amount * budget_factor)),
                        "V1",
                    )
                )

    # Brand-level monthly support / region / HQ costs and budgets.
    monthly_revenue = {}
    for (_store_id, month_key), revenue in actual.items():
        monthly_revenue[month_key] = monthly_revenue.get(month_key, 0) + revenue
    for month_key, revenue in monthly_revenue.items():
        region_amount = int(revenue * 0.02)
        hq_amount = int(revenue * 0.03)
        if region_amount > 0:
            expense_rows.append((None, month_key, "OTHER", "REGION", "BRAND", region_amount, "区域管理成本"))
            budget_rows.append((None, month_key, "OTHER", "REGION", max(0, int(region_amount * 0.95)), "V1"))
        if hq_amount > 0:
            expense_rows.append((None, month_key, "OTHER", "HQ", "BRAND", hq_amount, "总部管理成本"))
            budget_rows.append((None, month_key, "OTHER", "HQ", max(0, int(hq_amount * 1.05)), "V1"))

    conn.executemany(
        """
        INSERT INTO fact_store_expenses
        (store_id, month_key, expense_type, expense_scope, cost_bearer, amount_cents, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        expense_rows,
    )
    conn.executemany(
        """
        INSERT INTO fact_budget
        (store_id, month_key, budget_type, budget_scope, budget_amount_cents, version)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        budget_rows,
    )
    conn.commit()
    print(f"  expenses={len(expense_rows):,} budgets={len(budget_rows):,}")


def generate_coupons(
    conn: sqlite3.Connection,
    rng: np.random.Generator,
    campaigns: list[Campaign],
    count: int,
) -> None:
    order_rows = conn.execute(
        """
        SELECT order_id, customer_id, campaign_id, order_date_key, order_ts
        FROM fact_orders
        WHERE customer_id IS NOT NULL
          AND status IN ('PAID', 'COMPLETED', 'PARTIAL_REFUND', 'REFUNDED')
        ORDER BY order_id
        """
    ).fetchall()
    used_count = min(int(count * 0.60), len(order_rows))
    used_indices = rng.choice(len(order_rows), size=used_count, replace=False) if used_count > 0 else []
    used_orders = [order_rows[int(i)] for i in used_indices]

    rows = []
    seq = 0
    for order in used_orders:
        seq += 1
        order_date = date.fromisoformat(str(order["order_date_key"]))
        issue_date = max(date(2026, 1, 1), order_date - timedelta(days=int(rng.integers(0, 21))))
        campaign_id = order["campaign_id"] or int(rng.integers(1, len(campaigns) + 1))
        rows.append(
            (
                f"CPN2026{seq:07d}",
                int(campaign_id),
                int(order["customer_id"]),
                ts(issue_date, 10, 0),
                iso(issue_date),
                str(order["order_ts"]),
                str(order["order_date_key"]),
                int(order["order_id"]),
                int(rng.integers(300, 801)),
                "USED",
            )
        )

    remaining = count - seq
    for _ in range(int(remaining * 0.80)):
        seq += 1
        issue_day = date(2026, 1, 1) + timedelta(days=int(rng.integers(0, 365)))
        customer_id = int(rng.integers(1, 30001))
        campaign_id = int(rng.integers(1, len(campaigns) + 1))
        rows.append(
            (
                f"CPN2026{seq:07d}",
                campaign_id,
                customer_id,
                ts(issue_day, 9, 30),
                iso(issue_day),
                None,
                None,
                None,
                0,
                "ISSUED",
            )
        )
    while seq < count:
        seq += 1
        issue_day = date(2026, 1, 1) + timedelta(days=int(rng.integers(0, 300)))
        customer_id = int(rng.integers(1, 30001))
        campaign_id = int(rng.integers(1, len(campaigns) + 1))
        rows.append(
            (
                f"CPN2026{seq:07d}",
                campaign_id,
                customer_id,
                ts(issue_day, 9, 30),
                iso(issue_day),
                None,
                None,
                None,
                0,
                "EXPIRED",
            )
        )

    conn.executemany(
        """
        INSERT INTO fact_coupon_usage
        (coupon_code, campaign_id, customer_id, issued_at, issued_date_key,
         used_at, used_date_key, order_id, discount_amount_cents, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    print(f"  coupons={len(rows):,}")


def update_metadata(conn: sqlite3.Connection, config: dict) -> None:
    values = {
        "data_status": "SIMULATED",
        "phase": "P3",
        "generated_at": utc_now(),
        "seed": str(config["seed"]),
        "order_count": str(config["order_count"]),
        "data_version": "P3_V1",
    }
    for key, value in values.items():
        conn.execute(
            """
            INSERT INTO app_meta (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at
            """,
            (key, value, utc_now()),
        )
    conn.commit()


def main() -> None:
    args = parse_args()
    config = load_config(args)
    rng = np.random.default_rng(int(config["seed"]))

    conn = connect(args.db, readonly=False)
    try:
        version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        if version != 2:
            raise RuntimeError("P2 schema v2 is required before generating P3 data.")

        # Drop total-sync triggers for the bulk load; the generator writes the
        # correct header amounts directly. Triggers are recreated afterwards.
        drop_business_triggers(conn)

        existing = conn.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0]
        if existing and not args.reset:
            raise RuntimeError(
                f"fact_orders already has {existing:,} rows; pass --reset to regenerate."
            )
        if args.reset:
            print("Resetting existing simulation data...")
            reset_data(conn)
        else:
            conn.execute(
                "UPDATE app_meta SET value = 'GENERATING', updated_at = ? WHERE key = 'data_status'",
                (utc_now(),),
            )
            conn.commit()

        print("Building dimensions...")
        insert_date_dimension(conn, date(2022, 1, 1), date(2029, 12, 31))
        region_branch_ids = build_regions_and_branches(conn, rng)
        stores = build_stores(
            conn,
            rng,
            region_branch_ids,
            int(config["store_count"]),
            int(config["direct_store_count"]),
            int(config["franchise_store_count"]),
        )
        products = build_products(conn, rng)
        customers = build_customers(conn, rng, stores, int(config["customer_count"]))
        campaigns = build_campaigns(
            conn, rng, config["start_date"], config["end_date"], int(config["campaign_count"])
        )
        print(f"  regions={len(REGIONS)} branches=11 stores={len(stores)} products={len(products)} customers={len(customers)} campaigns={len(campaigns)}")

        print(f"Generating {config['order_count']:,} orders...")
        generate_orders(conn, rng, config, stores, products, customers, campaigns)

        print("Generating expenses and budgets...")
        generate_expenses_and_budgets(
            conn, rng, stores, config["start_date"], config["end_date"]
        )

        print("Generating coupon issuance/usage...")
        coupon_count = min(30_000, max(1_000, int(config["order_count"]) // 2))
        generate_coupons(conn, rng, campaigns, coupon_count)

        # Recreate triggers/views before validation so constraints and quality
        # views are active against the generated data.
        print("Recreating triggers and views...")
        init_db(args.db)

        update_metadata(conn, config)
        print("P3 generation complete.")
    except Exception:
        conn.rollback()
        conn.execute(
            "UPDATE app_meta SET value = 'FAILED', updated_at = ? WHERE key = 'data_status'",
            (utc_now(),),
        )
        conn.commit()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
