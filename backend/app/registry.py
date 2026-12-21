"""Single source of truth for all 25 NSE broad-market and sector indices.

Every other module (data generation, providers, rankings, digest, frontend via
API) reads from this registry instead of hard-coding index lists.
"""

from dataclasses import dataclass
from typing import Literal

IndexCategory = Literal["broad", "sector"]


@dataclass(frozen=True)
class IndexDef:
    symbol: str
    name: str
    nse_name: str
    category: IndexCategory
    description: str
    mf_category: str
    keywords: tuple[str, ...]


INDICES: tuple[IndexDef, ...] = (
    # Broad market (5)
    IndexDef(
        symbol="NIFTY_50",
        name="Nifty 50",
        nse_name="NIFTY 50",
        category="broad",
        description="Benchmark index of the 50 largest, most liquid NSE companies.",
        mf_category="Large Cap / Nifty 50 Index",
        keywords=("nifty 50", "benchmark", "sensex", "indian equities"),
    ),
    IndexDef(
        symbol="NIFTY_NEXT_50",
        name="Nifty Next 50",
        nse_name="NIFTY NEXT 50",
        category="broad",
        description="50 large-cap companies ranked just below the Nifty 50.",
        mf_category="Nifty Next 50 / Large Cap",
        keywords=("nifty next 50", "junior nifty", "large cap"),
    ),
    IndexDef(
        symbol="NIFTY_MIDCAP_150",
        name="Nifty Midcap 150",
        nse_name="NIFTY MIDCAP 150",
        category="broad",
        description="150 mid-sized companies ranked 101 to 250 by market cap.",
        mf_category="Mid Cap",
        keywords=("midcap", "nifty midcap 150", "mid cap"),
    ),
    IndexDef(
        symbol="NIFTY_SMALLCAP_250",
        name="Nifty Smallcap 250",
        nse_name="NIFTY SMALLCAP 250",
        category="broad",
        description="250 smaller companies ranked 251 to 500 by market cap.",
        mf_category="Small Cap",
        keywords=("smallcap", "nifty smallcap 250", "small cap"),
    ),
    IndexDef(
        symbol="NIFTY_500",
        name="Nifty 500",
        nse_name="NIFTY 500",
        category="broad",
        description="Broad-market index covering the top 500 NSE-listed companies.",
        mf_category="Flexi Cap / Multi Cap / Nifty 500",
        keywords=("nifty 500", "broad market", "flexi cap"),
    ),
    # Sector / Thematic (20)
    IndexDef(
        symbol="NIFTY_BANK",
        name="Nifty Bank",
        nse_name="NIFTY BANK",
        category="sector",
        description="Most liquid and large Indian banking stocks.",
        mf_category="Banking & Financial Services",
        keywords=("bank nifty", "indian banks", "rbi", "hdfc bank", "icici bank"),
    ),
    IndexDef(
        symbol="NIFTY_PVT_BANK",
        name="Nifty Private Bank",
        nse_name="NIFTY PRIVATE BANK",
        category="sector",
        description="Private sector banks listed on NSE.",
        mf_category="Banking & Financial Services",
        keywords=("private bank", "hdfc bank", "icici bank", "kotak", "axis bank"),
    ),
    IndexDef(
        symbol="NIFTY_PSU_BANK",
        name="Nifty PSU Bank",
        nse_name="NIFTY PSU BANK",
        category="sector",
        description="Public sector (state-owned) banks in India.",
        mf_category="PSU / Banking & Financial Services",
        keywords=("psu bank", "sbi", "pnb", "bank of baroda", "public sector bank"),
    ),
    IndexDef(
        symbol="NIFTY_FIN_SERVICE",
        name="Nifty Financial Services",
        nse_name="NIFTY FINANCIAL SERVICES",
        category="sector",
        description="Banks, NBFCs, insurers, and financial institutions.",
        mf_category="Banking & Financial Services",
        keywords=("financial services", "nbfc", "bajaj finance", "insurance", "rbi"),
    ),
    IndexDef(
        symbol="NIFTY_IT",
        name="Nifty IT",
        nse_name="NIFTY IT",
        category="sector",
        description="Indian information technology and software services exporters.",
        mf_category="IT / Technology",
        keywords=("nifty it", "tcs", "infosys", "wipro", "hcl tech", "it stocks"),
    ),
    IndexDef(
        symbol="NIFTY_PHARMA",
        name="Nifty Pharma",
        nse_name="NIFTY PHARMA",
        category="sector",
        description="Indian pharmaceutical manufacturers and drug exporters.",
        mf_category="Pharma & Healthcare",
        keywords=("pharma", "sun pharma", "dr reddy", "cipla", "usfda", "drug"),
    ),
    IndexDef(
        symbol="NIFTY_HEALTHCARE",
        name="Nifty Healthcare",
        nse_name="NIFTY HEALTHCARE INDEX",
        category="sector",
        description="Hospitals, diagnostics, and pharmaceutical companies.",
        mf_category="Pharma & Healthcare",
        keywords=("healthcare", "hospital", "apollo", "diagnostics", "pharma"),
    ),
    IndexDef(
        symbol="NIFTY_AUTO",
        name="Nifty Auto",
        nse_name="NIFTY AUTO",
        category="sector",
        description="Automakers, two-wheelers, and auto component manufacturers.",
        mf_category="Auto & Transportation",
        keywords=("auto", "maruti", "tata motors", "mahindra", "ev", "two wheeler"),
    ),
    IndexDef(
        symbol="NIFTY_FMCG",
        name="Nifty FMCG",
        nse_name="NIFTY FMCG",
        category="sector",
        description="Fast-moving consumer goods and staples companies.",
        mf_category="Consumption / FMCG",
        keywords=("fmcg", "hul", "itc", "nestle", "britannia", "rural demand"),
    ),
    IndexDef(
        symbol="NIFTY_METAL",
        name="Nifty Metal",
        nse_name="NIFTY METAL",
        category="sector",
        description="Steel, aluminium, copper, and mining companies.",
        mf_category="Commodities / Metals",
        keywords=("metal", "tata steel", "hindalco", "jsw steel", "vedanta", "steel"),
    ),
    IndexDef(
        symbol="NIFTY_REALTY",
        name="Nifty Realty",
        nse_name="NIFTY REALTY",
        category="sector",
        description="Real estate developers and property companies.",
        mf_category="Real Estate / Infrastructure",
        keywords=("realty", "real estate", "dlf", "godrej properties", "oberoi"),
    ),
    IndexDef(
        symbol="NIFTY_ENERGY",
        name="Nifty Energy",
        nse_name="NIFTY ENERGY",
        category="sector",
        description="Power generation, transmission, oil, gas, and renewables.",
        mf_category="Energy & Power",
        keywords=("energy", "power", "ntpc", "power grid", "reliance", "renewable"),
    ),
    IndexDef(
        symbol="NIFTY_OIL_GAS",
        name="Nifty Oil & Gas",
        nse_name="NIFTY OIL & GAS",
        category="sector",
        description="Upstream oil producers, refiners, and city gas distributors.",
        mf_category="Energy / Oil & Gas",
        keywords=("oil", "gas", "ongc", "bpcl", "ioc", "crude", "gail"),
    ),
    IndexDef(
        symbol="NIFTY_MEDIA",
        name="Nifty Media",
        nse_name="NIFTY MEDIA",
        category="sector",
        description="Broadcasting, publishing, and entertainment companies.",
        mf_category="Media & Entertainment",
        keywords=("media", "zee", "sun tv", "pvr inox", "entertainment"),
    ),
    IndexDef(
        symbol="NIFTY_CONSR_DURBL",
        name="Nifty Consumer Durables",
        nse_name="NIFTY CONSUMER DURABLES",
        category="sector",
        description="Appliances, electronics, jewellery, and discretionary durables.",
        mf_category="Consumer Discretionary",
        keywords=("consumer durables", "titan", "havells", "voltas", "dixon"),
    ),
    IndexDef(
        symbol="NIFTY_CHEMICALS",
        name="Nifty Chemicals",
        nse_name="NIFTY CHEMICALS",
        category="sector",
        description="Specialty, agro, and industrial chemical manufacturers.",
        mf_category="Chemicals / Thematic",
        keywords=("chemicals", "pi industries", "srf", "upl", "specialty chemical"),
    ),
    IndexDef(
        symbol="NIFTY_CEMENT",
        name="Nifty Cement",
        nse_name="NIFTY CEMENT",
        category="sector",
        description="Major Indian cement and building-material producers.",
        mf_category="Infrastructure / Manufacturing",
        keywords=("cement", "ultratech", "ambuja", "shree cement", "acc"),
    ),
    IndexDef(
        symbol="NIFTY_INFRA",
        name="Nifty Infrastructure",
        nse_name="NIFTY INFRASTRUCTURE",
        category="sector",
        description="Construction, ports, telecom, power, and capital goods.",
        mf_category="Infrastructure",
        keywords=("infrastructure", "infra", "l&t", "capex", "highways", "ports"),
    ),
    IndexDef(
        symbol="NIFTY_INDIA_DEFENCE",
        name="Nifty India Defence",
        nse_name="NIFTY INDIA DEFENCE",
        category="sector",
        description="Aerospace, defence electronics, and shipbuilders.",
        mf_category="Defence Thematic",
        keywords=("defence", "hal", "bel", "mazagon", "cochin shipyard", "defense"),
    ),
    IndexDef(
        symbol="NIFTY_COMMODITIES",
        name="Nifty Commodities",
        nse_name="NIFTY COMMODITIES",
        category="sector",
        description="Diversified commodities including oil, metals, cement, and power.",
        mf_category="Commodities",
        keywords=("commodities", "commodity", "crude", "metals", "cement"),
    ),
)

BENCHMARK_SYMBOL = "NIFTY_50"
INDEX_BY_SYMBOL: dict[str, IndexDef] = {idx.symbol: idx for idx in INDICES}
BROAD_INDICES: tuple[IndexDef, ...] = tuple(i for i in INDICES if i.category == "broad")
SECTOR_INDICES: tuple[IndexDef, ...] = tuple(i for i in INDICES if i.category == "sector")


def get_index(symbol: str) -> IndexDef | None:
    return INDEX_BY_SYMBOL.get(symbol.upper())
