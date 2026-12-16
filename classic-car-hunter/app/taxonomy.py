"""Standardized Vehicle Taxonomy, Portal Slugs, and Network Hierarchy Rules for Classic Car Hunter."""

from __future__ import annotations
from datetime import datetime
import re
from typing import Any, Optional

MIN_IMPORT_AGE_YEARS = 30


def get_max_importable_year() -> int:
    """Return the newest manufacturing year eligible for Brazil classic-car import (>= 30 years old)."""
    return datetime.now().year - MIN_IMPORT_AGE_YEARS


def normalize_slug(text: str) -> str:
    """Transform text into a standard alphanumeric slug."""
    s = str(text or "").strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"[\s_]+", "-", s).strip("-")


def _default_portal_slugs(canonical_name: str, slug: str, overrides: Optional[dict[str, str]] = None) -> dict[str, str]:
    """Build standardized slugs across all 18 US classified & auction portals."""
    under_slug = slug.replace("-", "_")
    base = {
        "ebay": canonical_name,
        "hemmings": slug,
        "classiccars": slug,
        "autotrader": under_slug,
        "bringatrailer": slug,
        "classiccom": slug,
        "carscom": slug,
        "cargurus": canonical_name,
        "streetside": slug,
        "carsandbids": slug,
        "mecum": canonical_name,
        "barrettjackson": canonical_name,
        "rmsothebys": canonical_name,
        "bonhams": canonical_name,
        "hagerty": slug,
        "pcarmarket": canonical_name,
        "copart": canonical_name,
        "iaai": canonical_name,
    }
    if overrides:
        base.update(overrides)
    return base


def _gn(label: str, ymin: int, ymax: int, variants: Optional[list[str]] = None) -> dict[str, Any]:
    return {
        "id": f"{ymin}-{ymax}-{normalize_slug(label)[:24]}",
        "label": f"{label} ({ymin})" if ymin == ymax else f"{label} ({ymin}–{ymax})",
        "short_name": label,
        "year_min": ymin,
        "year_max": ymax,
        "variants": variants or [],
    }


# Curated authentic automotive generations by (Make, Model)
CURATED_GENERATIONS: dict[tuple[str, str], list[dict[str, Any]]] = {
    # FORD
    ("Ford", "Mustang"): [
        _gn("1ª Ger • Fase 1 Early Pony", 1964, 1966, ["Fastback 2+2", "Convertible", "Hardtop", "GT", "K-Code 289"]),
        _gn("1ª Ger • Fase 2 Fastback / Bullitt", 1967, 1968, ["Fastback", "GT", "GTA", "390 S-Code", "428 Cobra Jet", "California Special", "Convertible"]),
        _gn("1ª Ger • Fase 3 Boss & Mach 1", 1969, 1970, ["Mach 1", "Boss 302", "Boss 429", "SportsRoof", "Grande", "Convertible"]),
        _gn("1ª Ger • Fase 4 Big Body", 1971, 1973, ["Mach 1", "Boss 351", "SportsRoof", "Convertible"]),
        _gn("2ª Ger • Mustang II", 1974, 1978, ["Cobra II", "King Cobra", "Mach 1", "Ghia"]),
        _gn("3ª Ger • Fox Body", 1979, 1993, ["GT 5.0", "LX 5.0 Notchback", "SVO Turbo", "SVT Cobra", "Convertible"]),
        _gn("4ª Ger • SN95 & New Edge", 1994, 2004, ["SVT Cobra Terminator", "Mach 1", "Bullitt", "GT", "Saleen"]),
        _gn("5ª Ger • S197 Retro", 2005, 2014, ["GT", "Boss 302", "Shelby GT500", "Bullitt", "California Special"]),
        _gn("6ª Ger • S550", 2015, 2023, ["GT 5.0", "Shelby GT350", "Shelby GT500", "Mach 1", "Bullitt"]),
    ],
    ("Ford", "Bronco"): [
        _gn("1ª Ger • Early Bronco Clássico", 1966, 1977, ["Wagon", "Half Cab", "Roadster", "Ranger", "Sport", "302 V8"]),
        _gn("2ª Ger • Full-Size 78–79", 1978, 1979, ["Ranger XLT", "Custom", "Free Wheeling", "4x4"]),
        _gn("3ª Ger • Bullnose", 1980, 1986, ["Eddie Bauer", "XLT", "4x4"]),
        _gn("4ª Ger • Bricknose", 1987, 1991, ["Eddie Bauer", "XLT", "Nite", "4x4"]),
        _gn("5ª Ger • OBS (Old Body Style)", 1992, 1996, ["Eddie Bauer", "XLT", "Nite", "5.8L V8"]),
    ],
    ("Ford", "Thunderbird"): [
        _gn("1ª Ger • Baby Bird 2-Lugares", 1955, 1957, ["Porthole Hardtop", "Convertible", "E-Code", "F-Code Supercharged"]),
        _gn("2ª Ger • Square Bird", 1958, 1960, ["Convertible", "Hardtop", "Sunroof", "430 V8"]),
        _gn("3ª Ger • Bullet Bird", 1961, 1963, ["Sports Roadster", "Convertible", "Landau", "M-Code Tri-Power"]),
        _gn("4ª Ger • Flair Bird", 1964, 1966, ["Convertible", "Town Landau", "Hardtop"]),
        _gn("5ª Ger • Glamour Bird", 1967, 1971, ["Suicide Doors 4-Door", "2-Door Landau", "429 Thunder Jet"]),
        _gn("6ª–10ª Ger • Personal Luxury", 1972, 1997, ["Turbo Coupe", "Super Coupe SC", "Heritage"]),
        _gn("11ª Ger • Retro Roadster", 2002, 2005, ["007 Edition", "50th Anniversary", "Hardtop", "Convertible"]),
    ],
    ("Ford", "F-1 / F-100"): [
        _gn("1ª Ger • F-1 Bonus Built", 1948, 1952, ["F-1", "Half-Ton", "Flathead V8", "5-Window"]),
        _gn("2ª Ger • F-100 Slant Cab", 1953, 1956, ["1956 Big Back Window", "Custom Cab", "Short Bed"]),
        _gn("3ª Ger • Fridge F-100", 1957, 1960, ["Styleside", "Flareside", "Custom Cab"]),
        _gn("4ª Ger • Slick 60s / Unibody", 1961, 1966, ["Unibody", "Twin I-Beam", "Custom Cab", "Ranger"]),
        _gn("5ª Ger • Bumpside", 1967, 1972, ["Ranger", "Ranger XLT", "Sport Custom", "Short Bed"]),
        _gn("6ª Ger • Dentside", 1973, 1979, ["Ranger XLT", "Free Wheeling", "Short Bed", "Explorer"]),
        _gn("7ª Ger • Bullnose F-100", 1980, 1983, ["XLT Lariat", "Flareside", "Short Bed"]),
    ],
    ("Ford", "F-150"): [
        _gn("6ª Ger • Dentside F-150", 1975, 1979, ["Ranger XLT", "4x4 Short Bed", "Free Wheeling"]),
        _gn("7ª Ger • Bullnose", 1980, 1986, ["XLT Lariat", "4x4", "Flareside"]),
        _gn("8ª Ger • Bricknose", 1987, 1991, ["XLT Lariat", "Nite", "4x4"]),
        _gn("9ª Ger • OBS & SVT Lightning", 1992, 1996, ["SVT Lightning 1st Gen", "Eddie Bauer", "XLT", "4x4"]),
        _gn("10ª Ger • SVT Lightning Supercharged", 1997, 2004, ["SVT Lightning", "Harley-Davidson", "FX4"]),
    ],
    ("Ford", "F-250"): [
        _gn("2ª–4ª Ger • Clássica 53–66", 1953, 1966, ["4x4", "Custom Cab", "Flareside"]),
        _gn("5ª Ger • Bumpside Highboy", 1967, 1972, ["Highboy 4x4", "Camper Special", "Sport Custom"]),
        _gn("6ª Ger • Dentside Highboy", 1973, 1979, ["Highboy 4x4", "Ranger XLT", "SuperCab"]),
    ],
    ("Ford", "Galaxie"): [
        _gn("1ª Ger • Galaxie 1959", 1959, 1959, ["Skyliner Retractable", "Sunliner", "Fairlane 500 Galaxie"]),
        _gn("2ª Ger • Starliner / 500XL", 1960, 1964, ["Starliner Fastback", "500 XL", "Sunliner", "406", "427 R-Code"]),
        _gn("3ª Ger • Faróis Verticais / 7-Litre", 1965, 1968, ["500 LTD", "7-Litre 428", "500 XL", "Fastback", "Convertible"]),
        _gn("4ª Ger • Full-Size 69–74", 1969, 1974, ["XL", "SportsRoof", "Convertible", "429"]),
    ],
    ("Ford", "Fairlane"): [
        _gn("1ª Ger • Crown Vic & Thunderbird V8", 1955, 1956, ["Crown Victoria", "Victoria", "Sunliner"]),
        _gn("2ª Ger • Skyliner Retractable", 1957, 1959, ["500 Skyliner", "Sunliner", "Club Victoria"]),
        _gn("3ª–4ª Ger • Intermediate & Thunderbolt", 1962, 1965, ["500 Sports Coupe", "K-Code 289", "Thunderbolt"]),
        _gn("5ª Ger • Muscle GT / GTA", 1966, 1967, ["GT", "GTA", "390", "427", "Convertible", "Hardtop"]),
        _gn("6ª Ger • Cobra / Fastback", 1968, 1970, ["Cobra 428 CJ", "500 Fastback", "Torino GT"]),
    ],
    ("Ford", "Falcon"): [
        _gn("1ª Ger • Round Body", 1960, 1963, ["Futura", "Sprint V8", "Convertible", "Squire Woodie"]),
        _gn("2ª Ger • Squared Styling Sprint", 1964, 1965, ["Sprint V8", "Futura", "Convertible", "Hardtop"]),
        _gn("3ª Ger • Club Coupe", 1966, 1970, ["Futura Sports Coupe", "1970.5 429 Cobra Jet"]),
    ],
    ("Ford", "Gran Torino / Torino"): [
        _gn("1ª Ger • Torino GT & Talladega", 1968, 1969, ["GT Fastback", "Cobra 428", "Talladega", "Convertible"]),
        _gn("2ª Ger • Torino Cobra", 1970, 1971, ["Cobra 429 SCJ", "GT SportsRoof", "Convertible"]),
        _gn("3ª Ger • Gran Torino Sport", 1972, 1976, ["Gran Torino Sport Fastback", "Starsky & Hutch", "Q-Code"]),
    ],
    ("Ford", "Deluxe / 1932-1948"): [
        _gn("1932 Ford • Deuce V8", 1932, 1932, ["3-Window Coupe", "5-Window Coupe", "Roadster", "Highboy", "Phaeton"]),
        _gn("Model 40 • 1933–1934", 1933, 1934, ["3-Window Coupe", "5-Window", "Cabriolet", "Vicky"]),
        _gn("Slantback & Fat Fender • 1935–1940", 1935, 1940, ["1940 Deluxe Coupe", "1939 Deluxe", "1936 Roadster", "Woodie"]),
        _gn("Super Deluxe • 1941–1948", 1941, 1948, ["Sportsman Woodie", "Convertible", "Club Coupe"]),
    ],
    ("Ford", "GT / GT40"): [
        _gn("1ª Ger • Ford GT 2005–2006", 2005, 2006, ["Heritage Gulf", "5.4L Supercharged", "6-Speed"]),
        _gn("2ª Ger • EcoBoost Carbon", 2017, 2022, ["Carbon Series", "Heritage"]),
    ],
    # CHEVROLET
    ("Chevrolet", "Corvette"): [
        _gn("C1 • 1ª Ger Solid Axle", 1953, 1962, ["1953-1955", "1956-1957 Single Headlight", "1958-1960 Dual Headlight", "1961-1962 Ducktail", "Fuelie"]),
        _gn("C2 • 2ª Ger Sting Ray", 1963, 1967, ["1963 Split Window", "Coupe", "Convertible", "327 Fuelie", "396", "427 Big Block", "L79"]),
        _gn("C3 • 3ª Ger Chrome Bumper", 1968, 1972, ["T-Top Coupe", "Convertible", "427", "454 LS5/LS6", "LT-1"]),
        _gn("C3 • 3ª Ger Late Shark", 1973, 1982, ["L82", "1978 Pace Car", "25th Anniversary", "Collector Edition"]),
        _gn("C4 • 4ª Ger", 1984, 1996, ["ZR-1 LT5", "Grand Sport 1996", "Callaway Twin-Turbo", "Convertible"]),
        _gn("C5 • 5ª Ger", 1997, 2004, ["Z06 FRC", "Convertible", "50th Anniversary", "6-Speed"]),
        _gn("C6 • 6ª Ger", 2005, 2013, ["Z06 7.0L LS7", "ZR1 Supercharged", "Grand Sport", "427 Convertible"]),
        _gn("C7 • 7ª Ger Stingray", 2014, 2019, ["Z06", "ZR1", "Grand Sport", "7-Speed Manual"]),
    ],
    ("Chevrolet", "Camaro"): [
        _gn("1ª Ger • F-Body Clássico", 1967, 1969, ["RS/SS", "Z/28 302", "SS 396", "SS 350", "Pace Car", "Yenko / COPO", "Convertible"]),
        _gn("2ª Ger • Early Chrome/Split Bumper", 1970, 1973, ["RS Split Bumper", "Z28 LT-1", "SS 396"]),
        _gn("2ª Ger • Late Z28", 1974, 1981, ["Z28", "Berlinetta", "T-Top", "4-Speed"]),
        _gn("3ª Ger • IROC-Z / Z28", 1982, 1992, ["IROC-Z", "Z28", "1LE", "B4C", "25th Anniversary", "Convertible"]),
        _gn("4ª Ger • LS1 / LT1", 1993, 2002, ["SS SLP", "Z28", "35th Anniversary", "6-Speed"]),
        _gn("5ª Ger • Retro SS / ZL1 / Z28", 2010, 2015, ["SS", "ZL1 Supercharged", "Z/28 7.0L LS7", "1LE"]),
        _gn("6ª Ger • Alpha Platform", 2016, 2024, ["SS 1LE", "ZL1 1LE", "Collector's Edition"]),
    ],
    ("Chevrolet", "Chevelle"): [
        _gn("1ª Ger • Early Square Body", 1964, 1965, ["Malibu SS", "Z16 396", "L79 327", "Convertible"]),
        _gn("1ª Ger • Coke Bottle", 1966, 1967, ["SS 396", "L78", "Malibu", "Convertible", "Sport Coupe"]),
        _gn("2ª Ger • Semi-Fastback", 1968, 1969, ["SS 396", "Yenko 427", "COPO", "Malibu", "Convertible"]),
        _gn("2ª Ger • Peak Muscle 1970", 1970, 1970, ["SS 454 LS6", "SS 454 LS5", "SS 396", "Cowl Induction", "Convertible"]),
        _gn("2ª Ger • Single Headlight", 1971, 1972, ["SS 454", "Heavy Chevy", "Malibu", "Convertible"]),
    ],
    ("Chevrolet", "Impala"): [
        _gn("1ª Ger • Impala 1958", 1958, 1958, ["348 Tri-Power", "Convertible", "Sport Coupe"]),
        _gn("2ª Ger • Batwing Tailfins", 1959, 1960, ["348 V8", "Convertible", "2-Door Hardtop", "El Camino Base"]),
        _gn("3ª Ger • Bubble Top & SS 409", 1961, 1964, ["1961-1962 Bubble Top", "SS 409", "1963-1964 SS", "Lowrider", "Convertible"]),
        _gn("4ª Ger • Fastback & SS 427", 1965, 1970, ["SS 396", "SS 427", "Convertible", "Custom Coupe"]),
    ],
    ("Chevrolet", "Bel Air"): [
        _gn("1ª Ger • Early Bel Air", 1950, 1954, ["Hardtop Sport Coupe", "Convertible"]),
        _gn("2ª Ger • Tri-Five (55–57)", 1955, 1957, ["1955", "1956", "1957", "Fuelie 283", "Nomad Wagon", "Convertible", "2-Door Hardtop"]),
        _gn("3ª Ger • Sculptured 1958", 1958, 1958, ["348 V8", "Sport Coupe"]),
        _gn("4ª Ger • Batwing Fins", 1959, 1960, ["Sport Coupe", "2-Door Sedan"]),
        _gn("5ª Ger • Bubble Top 409", 1961, 1964, ["1961-1962 Bubble Top", "409 Dual Quad"]),
    ],
    ("Chevrolet", "Chevy II / Nova"): [
        _gn("1ª Ger • Chevy II", 1962, 1965, ["Nova SS", "Convertible", "Hardtop", "Wagon"]),
        _gn("2ª Ger • Super Nova / L79", 1966, 1967, ["Nova SS", "327 L79", "2-Door Hardtop"]),
        _gn("3ª Ger • Muscle Nova SS", 1968, 1972, ["SS 396", "SS 350", "Yenko Deuce", "COPO"]),
        _gn("3ª Ger • Late Bumper", 1973, 1974, ["Nova SS", "Hatchback"]),
    ],
    ("Chevrolet", "C10"): [
        _gn("1ª Ger • Action-Line", 1960, 1966, ["Apache 60-61", "Short Bed", "Fleetside", "Stepside", "Big Back Window"]),
        _gn("2ª Ger • Glamour Series", 1967, 1972, ["CST", "Cheyenne", "Short Bed", "Fleetside", "Stepside"]),
        _gn("3ª Ger • Squarebody Round Eye", 1973, 1980, ["Cheyenne", "Silverado", "Big 10", "Short Bed"]),
        _gn("3ª Ger • Squarebody Late", 1981, 1987, ["Silverado", "Scottsdale", "Short Box"]),
    ],
    ("Chevrolet", "Blazer / K5"): [
        _gn("1ª Ger • K5 Capota Total Removível", 1969, 1972, ["CST", "Cheyenne", "4x4", "Full Convertible"]),
        _gn("2ª Ger • Squarebody Full Convertible", 1973, 1975, ["Cheyenne", "Full Removable Top", "4x4"]),
        _gn("2ª Ger • Squarebody Half-Cab K5", 1976, 1991, ["Silverado", "Chalet", "4x4"]),
    ],
    ("Chevrolet", "El Camino"): [
        _gn("1ª Ger • Finned Tailfins", 1959, 1960, ["348 V8", "Tri-Power"]),
        _gn("2ª Ger • Chevelle Platform", 1964, 1967, ["Custom", "327", "396"]),
        _gn("3ª Ger • Muscle SS 396 / SS 454", 1968, 1972, ["SS 396", "SS 454 LS5/LS6", "Cowl Induction"]),
        _gn("4ª–5ª Ger • Colonnade & G-Body", 1973, 1987, ["SS", "Choo Choo Custom", "Conquista"]),
    ],
    # CADILLAC
    ("Cadillac", "Eldorado"): [
        _gn("1ª–2ª Ger • Early & Biarritz", 1953, 1956, ["1953 Roadster", "Biarritz Convertible", "Seville Hardtop"]),
        _gn("3ª Ger • Brougham & Shark Fins", 1957, 1958, ["Eldorado Brougham", "Biarritz", "Seville", "Tri-Power"]),
        _gn("4ª Ger • Giant Tailfins 59–60", 1959, 1960, ["1959 Biarritz", "Seville", "Brougham"]),
        _gn("5ª Ger • Biarritz Clássica", 1961, 1966, ["Biarritz Convertible", "Bucket Seats"]),
        _gn("6ª Ger • Razor-Edge Personal Luxury", 1967, 1970, ["429 V8", "472 V8", "500 V8", "Hidden Headlights"]),
        _gn("7ª Ger • Big Convertible 500ci", 1971, 1978, ["1976 Bicentennial Convertible", "Biarritz", "500 V8"]),
    ],
    ("Cadillac", "DeVille"): [
        _gn("1ª–2ª Ger • Coupe de Ville Clássico", 1949, 1956, ["Coupe de Ville", "Sedan de Ville", "Pillarless"]),
        _gn("3ª Ger • Tailfins 57–58", 1957, 1958, ["Coupe de Ville", "Sedan de Ville"]),
        _gn("4ª Ger • Rocket Tailfins 59–60", 1959, 1960, ["1959 Coupe de Ville", "1960 Coupe de Ville", "Flat Top"]),
        _gn("5ª Ger • Skeg Fins 61–64", 1961, 1964, ["Coupe de Ville", "Convertible", "Park Avenue"]),
        _gn("6ª Ger • Faróis Verticais 65–70", 1965, 1970, ["DeVille Convertible", "Coupe de Ville", "472 V8"]),
        _gn("7ª Ger • Full-Size 71–76", 1971, 1976, ["Coupe de Ville", "d'Elegance"]),
    ],
    ("Cadillac", "Series 62"): [
        _gn("2ª–3ª Ger • Pre-War & Fastback", 1940, 1949, ["Sedanette Fastback", "Convertible", "Club Coupe"]),
        _gn("4ª–5ª Ger • Anos 50 (50–58)", 1950, 1958, ["Convertible", "Coupe", "Hardtop"]),
        _gn("6ª Ger • Rocket Fins 59–60", 1959, 1960, ["1959 Convertible", "1959 Coupe", "1960 Convertible"]),
        _gn("7ª Ger • 1961–1964", 1961, 1964, ["Convertible", "Hardtop Coupe"]),
    ],
    ("Cadillac", "Eureka"): [
        _gn("Anos 50 • Round Body (54–58)", 1954, 1958, ["Hearse", "Ambulance", "Flower Car", "Landau"]),
        _gn("Tailfin Icônica • 1959–1960", 1959, 1960, ["1959 Eureka", "1960 Eureka", "Hearse", "Ambulance", "Flower Car"]),
        _gn("Anos 60 • 1961–1970", 1961, 1970, ["Hearse", "Funeral Coach", "Commercial Chassis"]),
    ],
    # DODGE & PLYMOUTH & PONTIAC
    ("Dodge", "Charger"): [
        _gn("1ª Ger • Fastback Clássico", 1966, 1967, ["426 Hemi", "383", "440 Magnum"]),
        _gn("2ª Ger • B-Body Icônico / Daytona", 1968, 1970, ["R/T", "Charger 500", "Daytona", "440 Magnum", "426 Hemi"]),
        _gn("3ª Ger • Fuselage", 1971, 1974, ["R/T", "Super Bee", "Rallye", "SE", "440 Six Pack"]),
    ],
    ("Dodge", "Challenger"): [
        _gn("1ª Ger • E-Body Muscle Clássico", 1970, 1974, ["R/T", "T/A 340 Six Pack", "426 Hemi", "440 Six Pack", "Convertible"]),
        _gn("3ª Ger • SRT8 / Hellcat / Demon", 2008, 2023, ["SRT8", "R/T Scat Pack", "SRT Hellcat", "SRT Demon", "Manual"]),
    ],
    ("Dodge", "Viper"): [
        _gn("1ª Ger • SR I Roadster", 1992, 1995, ["RT/10", "Side Pipes"]),
        _gn("2ª Ger • SR II GTS & RT/10", 1996, 2002, ["GTS Blue/White", "ACR", "RT/10"]),
        _gn("3ª–4ª Ger • ZB SRT-10", 2003, 2010, ["SRT-10 Coupe", "Roadster", "ACR"]),
        _gn("5ª Ger • VX Viper", 2013, 2017, ["GTS", "TA", "ACR Extreme"]),
    ],
    ("Plymouth", "Barracuda / 'Cuda"): [
        _gn("1ª Ger • Glassback Fastback", 1964, 1966, ["Formula S", "273 Commando"]),
        _gn("2ª Ger • A-Body Fastback/Notchback", 1967, 1969, ["Formula S", "340", "383", "440 'Cuda", "Convertible"]),
        _gn("3ª Ger • E-Body 'Cuda (70–74)", 1970, 1974, ["'Cuda", "Hemi 'Cuda", "440 Six Barrel", "AAR 'Cuda", "Shaker", "Convertible"]),
    ],
    ("Plymouth", "Road Runner"): [
        _gn("1ª Ger • B-Body & Superbird", 1968, 1970, ["383", "440+6", "426 Hemi", "1970 Superbird", "Air Grabber", "Convertible"]),
        _gn("2ª Ger • Fuselage", 1971, 1974, ["340", "383", "440+6", "GTX"]),
    ],
    ("Pontiac", "GTO"): [
        _gn("1ª Ger • Early GTO (64–65)", 1964, 1965, ["389 Tri-Power", "4-Speed", "Convertible", "Hardtop"]),
        _gn("1ª Ger • Coke Bottle (66–67)", 1966, 1967, ["389 Tri-Power", "400 HO", "Convertible", "Hardtop"]),
        _gn("2ª Ger • Endura & The Judge (68–72)", 1968, 1972, ["The Judge", "Ram Air III", "Ram Air IV", "455 HO", "Convertible"]),
        _gn("3ª–4ª Ger • 1973–1974", 1973, 1974, ["Colonnade", "Ventura GTO 350"]),
    ],
    ("Pontiac", "Firebird / Trans Am"): [
        _gn("1ª Ger • F-Body Clássico", 1967, 1969, ["400", "HO", "Ram Air", "1969 Trans Am", "Convertible"]),
        _gn("2ª Ger • Early Chrome/Endura & SD-455", 1970, 1973, ["Trans Am 455 HO", "Super Duty 455", "Formula 400"]),
        _gn("2ª Ger • Bandit / Screaming Eagle", 1974, 1981, ["Special Edition Bandit", "T-Top", "Trans Am 6.6L", "Turbo", "10th Anniversary"]),
        _gn("3ª Ger • Trans Am GTA", 1982, 1992, ["GTA", "1989 Turbo 20th Anniv", "Formula", "Firehawk"]),
        _gn("4ª Ger • Ram Air WS6 LS1", 1993, 2002, ["Trans Am WS6", "Firehawk", "30th Anniversary", "6-Speed"]),
    ],
    # BUICK, OLDSMOBILE, MERCURY, LINCOLN, JEEP
    ("Buick", "Riviera"): [
        _gn("1ª Ger • Clamshell Headlights", 1963, 1965, ["1965 Gran Sport", "Dual Quad 425 Nailhead"]),
        _gn("2ª Ger • Muscle GS", 1966, 1970, ["GS", "430", "455"]),
        _gn("3ª Ger • Boattail", 1971, 1973, ["Boattail", "GS Stage 1", "455"]),
    ],
    ("Oldsmobile", "442"): [
        _gn("1ª Ger • F-85 / Cutlass 442", 1964, 1967, ["W-30", "Tri-Power", "Convertible", "Holiday Coupe"]),
        _gn("2ª Ger • W-30 & Hurst/Olds", 1968, 1972, ["W-30", "Hurst/Olds", "W-25 OAI Hood", "Convertible", "4-Speed"]),
    ],
    ("Mercury", "Cougar"): [
        _gn("1ª Ger • Hidden Headlights & Eliminator", 1967, 1970, ["XR-7", "GT", "GT-E 427", "Eliminator", "Boss 302", "428 CJ", "Convertible"]),
        _gn("2ª Ger • 1971–1973", 1971, 1973, ["XR-7", "GT", "429 CJ", "Convertible"]),
    ],
    ("Lincoln", "Continental"): [
        _gn("1ª Ger • V12 Clássico Pré/Pós-Guerra", 1940, 1948, ["Cabriolet", "Club Coupe", "V12"]),
        _gn("2ª–3ª Ger • Mark II a V (56–60)", 1956, 1960, ["1956-1957 Mark II", "Convertible", "Breezeway"]),
        _gn("4ª Ger • Suicide Doors (61–69)", 1961, 1969, ["4-Door Convertible", "Suicide Door Sedan", "1966-1969 Coupe"]),
        _gn("5ª Ger • Full-Size (70–79)", 1970, 1979, ["Town Car", "Town Coupe", "460 V8"]),
    ],
    ("Jeep", "Wrangler"): [
        _gn("1ª Ger • YJ (Faróis Quadrados)", 1987, 1995, ["Sahara", "Renegade", "Islander", "4.0L"]),
        _gn("2ª Ger • TJ & LJ Unlimited", 1997, 2006, ["Rubicon", "Unlimited LJ", "Sahara", "4.0L Manual"]),
    ],
    ("Jeep", "Cherokee"): [
        _gn("1ª Ger • SJ Full-Size / Chief", 1974, 1983, ["Cherokee Chief", "Wide Track", "Golden Eagle", "2-Door"]),
        _gn("2ª Ger • XJ Clássica", 1984, 2001, ["Sport", "Classic", "Limited", "2-Door", "4.0L 4x4"]),
    ],
    # PORSCHE, BMW, MERCEDES-BENZ, VOLKSWAGEN
    ("Porsche", "911"): [
        _gn("F-Series • 911 Clássico Longhood", 1965, 1973, ["SWB 65-68", "911T", "911E", "911S", "Carrera RS", "Targa", "Coupe"]),
        _gn("G-Series • Impact Bumper / SC / 3.2", 1974, 1989, ["911S 2.7", "911SC", "Carrera 3.2 G50", "Speedster", "Targa", "Cabriolet"]),
        _gn("964 • Carrera 2 / Carrera 4", 1989, 1994, ["Carrera 2", "Carrera 4", "RS America", "Targa", "Cabriolet"]),
        _gn("993 • Último Air-Cooled", 1995, 1998, ["Carrera", "Carrera S", "Carrera 4S", "Targa", "Cabriolet"]),
        _gn("996 • 1º Water-Cooled", 1999, 2004, ["Carrera", "C4S", "GT3", "40th Anniversary"]),
        _gn("997 • 997.1 & 997.2", 2005, 2012, ["Carrera S", "Carrera GTS", "GT3", "GT3 RS", "Targa 4S"]),
        _gn("991 • 991.1 & 991.2", 2012, 2019, ["Carrera S", "GTS", "GT3", "GT3 Touring", "Targa"]),
        _gn("992 • Geração 992", 2020, 2024, ["Carrera S", "GTS", "GT3", "Targa 4 GTS"]),
    ],
    ("Porsche", "911 Turbo / 930"): [
        _gn("930 • Turbo Air-Cooled Clássico", 1975, 1989, ["3.0L Early", "3.3L", "Slantnose M505", "1989 G50 5-Speed"]),
        _gn("964 Turbo • 3.3 & 3.6", 1991, 1994, ["Turbo 3.3", "Turbo 3.6"]),
        _gn("993 Turbo • Twin-Turbo Air-Cooled", 1995, 1998, ["Twin-Turbo AWD", "Turbo S"]),
        _gn("996 & 997 Mezger Twin-Turbo", 2001, 2012, ["996 Turbo X50", "997.1 Manual", "997.2 PDK"]),
    ],
    ("Porsche", "356"): [
        _gn("Pre-A • Bent/Split Windshield", 1950, 1955, ["Coupe", "Cabriolet", "Speedster"]),
        _gn("356A • T1 & T2", 1956, 1959, ["Speedster", "Convertible D", "Coupe", "Cabriolet", "Carrera"]),
        _gn("356B • T5 & T6", 1960, 1963, ["Roadster", "Super 90", "Twin Grille", "Coupe", "Cabriolet"]),
        _gn("356C / SC • Freios a Disco", 1964, 1965, ["356C", "356SC", "Coupe", "Cabriolet"]),
    ],
    ("BMW", "M3"): [
        _gn("E30 • 1ª Ger DTM Homologation", 1987, 1991, ["Coupe", "Convertible", "Sport Evolution"]),
        _gn("E36 • 2ª Ger", 1995, 1999, ["Coupe", "Sedan", "Convertible", "Lightweight LTW"]),
        _gn("E46 • 3ª Ger S54", 2001, 2006, ["6-Speed Manual", "Competition ZCP", "Coupe", "Convertible"]),
        _gn("E90 / E92 / E93 • 4ª Ger V8", 2008, 2013, ["E92 Coupe", "E90 Sedan", "Competition", "Lime Rock"]),
    ],
    ("BMW", "M5"): [
        _gn("E28 • 1ª Ger M88/S38", 1988, 1988, ["5-Speed", "Black"]),
        _gn("E34 • 2ª Ger Hand-Built", 1991, 1993, ["3.6L S38"]),
        _gn("E39 • 3ª Ger S62 V8", 2000, 2003, ["6-Speed Manual", "LeMans Blue"]),
        _gn("E60 • 4ª Ger S85 V10", 2006, 2010, ["6-Speed Manual", "SMG"]),
    ],
    ("BMW", "3 Series"): [
        _gn("E21 • 1ª Ger", 1977, 1983, ["320i", "320is"]),
        _gn("E30 • 2ª Ger Clássica", 1984, 1991, ["325is", "325i Convertible", "325iX AWD", "318is"]),
        _gn("E36 • 3ª Ger", 1992, 1999, ["328is", "325is", "Convertible"]),
        _gn("E46 • 4ª Ger", 1999, 2006, ["330Ci ZHP", "330i", "Touring Wagon", "Convertible"]),
    ],
    ("Mercedes-Benz", "SL-Class"): [
        _gn("R129 • SL320 / SL500 / SL600", 1990, 2002, ["SL500", "SL600 V12", "Silver Arrow", "Panorama Hardtop"]),
        _gn("R230 • SL500 / SL55 / SL65 AMG", 2003, 2012, ["SL55 AMG Kompressor", "SL63 AMG", "SL65 V12 Biturbo", "SL550"]),
    ],
    ("Mercedes-Benz", "G-Class / G500 / G55"): [
        _gn("W460 • G-Wagen Clássica", 1979, 1990, ["280GE", "300GD Diesel", "SWB 2-Door", "Cabriolet"]),
        _gn("W463 Early • Europa / Import", 1990, 2001, ["G320", "G500", "Cabriolet"]),
        _gn("W463 USA • G500 / G55 / G63 AMG", 2002, 2018, ["G500", "G55 AMG", "G63 AMG", "G65 V12"]),
    ],
    ("Volkswagen", "Beetle / Fusca"): [
        _gn("Split Window • Zwitter", 1949, 1953, ["Split Rear Window", "Ragtop"]),
        _gn("Oval Window", 1953, 1957, ["Oval Rear Window", "Sunroof", "Cabriolet"]),
        _gn("Clássico Pré-67 (6V / Farol Deitado)", 1958, 1967, ["Sunroof", "1967 One-Year", "Karmann Cabriolet"]),
        _gn("Late & Super Beetle", 1968, 1979, ["Super Beetle Convertible", "1302/1303", "Triple White"]),
    ],
    ("Volkswagen", "Bus / Type 2 / Kombi"): [
        _gn("T1 • Split Window (Corujinha / Samba)", 1950, 1967, ["23-Window Samba", "21-Window", "15-Window", "11-Window", "Single Cab", "Double Cab"]),
        _gn("T2 • Bay Window (Clipper)", 1968, 1979, ["Westfalia Pop-Top Camper", "Deluxe", "Tin Top"]),
        _gn("T3 • Vanagon / Syncro", 1980, 1991, ["Vanagon Westfalia", "Syncro 4WD", "Carat"]),
    ],
    # BRITISH, ITALIAN & JAPANESE
    ("Jaguar", "E-Type"): [
        _gn("Series 1 • 3.8L Covered Headlights", 1961, 1964, ["Flat Floor", "OTS Roadster", "FHC Coupe"]),
        _gn("Series 1 • 4.2L Covered Headlights", 1965, 1967, ["OTS Roadster", "FHC Coupe", "2+2"]),
        _gn("Series 1.5 & Series 2", 1968, 1970, ["OTS Roadster", "FHC Coupe", "2+2"]),
        _gn("Series 3 • 5.3L V12", 1971, 1974, ["OTS Roadster", "2+2", "4-Speed Manual"]),
    ],
    ("Toyota", "Land Cruiser"): [
        _gn("J40 • FJ40 / FJ43 / FJ45 Clássico", 1960, 1984, ["FJ40 Hardtop", "FJ40 Soft Top", "FJ43", "FJ45 Pickup", "BJ40 Diesel"]),
        _gn("J55 • FJ55 Iron Pig Wagon", 1967, 1980, ["4x4 Wagon", "Two-Tone"]),
        _gn("J60 • FJ60 & FJ62", 1980, 1990, ["FJ60 Manual Round Headlight", "FJ62 Quad Headlight"]),
        _gn("J80 • FJ80 & FZJ80", 1991, 1997, ["Triple Factory Lockers", "40th Anniversary", "Collector's Edition"]),
    ],
    ("Toyota", "Supra"): [
        _gn("A40 / A60 • MkI & MkII Celica Supra", 1979, 1985, ["P-Type", "L-Type", "5-Speed"]),
        _gn("A70 • MkIII Turbo", 1986, 1992, ["Turbo", "Targa", "5-Speed"]),
        _gn("A80 • MkIV 2JZ Twin-Turbo", 1993, 1998, ["2JZ-GTE Twin-Turbo", "6-Speed V160", "Targa", "Hardtop"]),
    ],
    ("Mazda", "RX-7"): [
        _gn("1ª Ger • FB / SA22C", 1979, 1985, ["GSL-SE 13B", "GSL", "5-Speed"]),
        _gn("2ª Ger • FC3S", 1986, 1991, ["Turbo II", "Convertible", "GTU"]),
        _gn("3ª Ger • FD3S Twin-Turbo", 1993, 1995, ["R1", "R2", "Touring", "PEP", "5-Speed"]),
    ],
    ("Mazda", "MX-5 Miata"): [
        _gn("1ª Ger • NA (Farol Escamoteável)", 1990, 1997, ["M Edition", "R Package", "British Racing Green", "Hardtop"]),
        _gn("2ª Ger • NB & Mazdaspeed", 1999, 2005, ["Mazdaspeed Turbo", "10th Anniversary", "LS"]),
    ],
    ("Nissan", "Skyline"): [
        _gn("C10 • Hakosuka", 1969, 1972, ["2000GT", "GT-X", "GT-R"]),
        _gn("C110 • Kenmeri", 1973, 1977, ["2000GT-X", "Coupe"]),
        _gn("R32 • Skyline GT-R", 1989, 1994, ["GT-R RB26DETT", "V-Spec", "GTS-t"]),
        _gn("R33 • Skyline GT-R", 1995, 1998, ["GT-R", "V-Spec", "400R"]),
        _gn("R34 • Skyline GT-R", 1999, 2002, ["GT-R", "V-Spec", "M-Spec", "25GT-T"]),
    ],
    ("Acura", "NSX"): [
        _gn("NA1 • 3.0L Farol Escamoteável", 1991, 1996, ["Coupe", "NSX-T Targa", "5-Speed Manual"]),
        _gn("NA2 • 3.2L Farol Escamoteável", 1997, 2001, ["6-Speed Manual", "Zanardi Edition", "NSX-T"]),
        _gn("NA2 Facelift • Farol Fixo", 2002, 2005, ["NSX-T", "6-Speed Manual"]),
    ],
    ("Honda", "S2000"): [
        _gn("AP1 • 2.0L 9.000 RPM", 2000, 2003, ["F20C", "6-Speed"]),
        _gn("AP2 • 2.2L & CR Club Racer", 2004, 2009, ["CR Club Racer", "F22C1", "6-Speed"]),
    ],
}


def _resolve_model_generations(
    make_name: str,
    model_name: str,
    ymin: int,
    ymax: int,
    variants: list[str],
) -> list[dict[str, Any]]:
    curated = CURATED_GENERATIONS.get((make_name, model_name))
    if curated:
        return curated

    span = ymax - ymin
    if span <= 5:
        lbl = "Ano Único" if ymin == ymax else "Geração Clássica"
        return [_gn(lbl, ymin, ymax, variants)]

    # Split multi-year models into clean ~5-year generation phases so searches never mix decades
    gens: list[dict[str, Any]] = []
    step = 5 if span <= 20 else (6 if span <= 32 else 8)
    cur = ymin
    idx = 1
    while cur <= ymax:
        end = min(ymax, cur + step - 1)
        if ymax - end <= 2:
            end = ymax
        gens.append(_gn(f"{idx}ª Fase / Geração", cur, end, variants))
        cur = end + 1
        idx += 1
    return gens


def _md(
    name: str,
    ymin: int,
    ymax: int,
    variants: Optional[list[str]] = None,
    slug: Optional[str] = None,
    overrides: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    s = slug or normalize_slug(name)
    return {
        "canonical_name": name,
        "slug": s,
        "year_min_typical": ymin,
        "year_max_typical": ymax,
        "common_variants": variants or [],
        "portal_slugs": _default_portal_slugs(name, s, overrides),
    }


def _mk(
    name: str,
    country: str,
    models: list[dict[str, Any]],
    slug: Optional[str] = None,
    overrides: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    s = slug or normalize_slug(name)
    enriched_models = []
    for m in sorted(models, key=lambda x: x["canonical_name"].lower()):
        gens = _resolve_model_generations(
            name,
            m["canonical_name"],
            m["year_min_typical"],
            m["year_max_typical"],
            m.get("common_variants", []),
        )
        m_copy = dict(m)
        m_copy["generations"] = gens
        enriched_models.append(m_copy)
    return {
        "canonical_name": name,
        "slug": s,
        "country": country,
        "portal_slugs": _default_portal_slugs(name, s, overrides),
        "models": enriched_models,
    }


CANONICAL_MAKES: list[dict[str, Any]] = sorted(
    [
        _mk("AC", "Reino Unido", [
            _md("Ace", 1953, 1963, ["Roadster", "Bristol", "Aceca"]),
            _md("Cobra", 1962, 1967, ["289", "427", "Roadster"]),
        ]),
        _mk("Acura", "Japão", [
            _md("Integra", 1986, 2001, ["Type R", "GS-R", "LS"]),
            _md("NSX", 1991, 2005, ["Coupe", "NSX-T Targa", "Manual", "Zanardi"]),
            _md("RSX", 2002, 2006, ["Type-S", "Base"]),
        ]),
        _mk("Alfa Romeo", "Itália", [
            _md("1600 / 1750 / 2000 GTV", 1963, 1977, ["Stepnose", "GTV", "Bertone Coupe"]),
            _md("4C", 2015, 2020, ["Coupe", "Spider", "Launch Edition"]),
            _md("Giulia", 1962, 1978, ["Super", "TI", "Sprint GT", "Quadrifoglio"]),
            _md("Giulietta", 1954, 1965, ["Spider", "Sprint", "Veloce"]),
            _md("Montreal", 1970, 1977, ["V8 Coupe"]),
            _md("Spider", 1966, 1994, ["Duetto", "Boat Tail", "Veloce", "Graduate", "Quadrifoglio"]),
        ]),
        _mk("AMC", "EUA", [
            _md("AMX", 1968, 1970, ["390", "Go Package", "2-Seater", "4-Speed"]),
            _md("Ambassador", 1958, 1974, ["Brougham", "SST", "Convertible", "Hardtop"]),
            _md("Eagle", 1980, 1988, ["4x4 Wagon", "SX/4", "Limited"]),
            _md("Gremlin", 1970, 1978, ["Gremlin X", "304 V8", "Levi's Edition"]),
            _md("Javelin", 1968, 1974, ["AMX", "SST", "Mark Donohue", "Trans-Am"]),
            _md("Matador", 1971, 1978, ["Machine", "Oleg Cassini", "Coupe"]),
            _md("Pacer", 1975, 1980, ["X", "D/L", "Wagon"]),
            _md("Rambler", 1958, 1969, ["SC/Rambler", "Hurst", "American", "Classic"]),
            _md("Rebel", 1967, 1970, ["The Machine", "SST", "Convertible"]),
        ]),
        _mk("Aston Martin", "Reino Unido", [
            _md("DB4", 1958, 1963, ["Series II", "GT", "Vantage", "Convertible"]),
            _md("DB5", 1963, 1965, ["Saloon", "Vantage", "Convertible"]),
            _md("DB6", 1965, 1970, ["Mk1", "Mk2", "Vantage", "Volante"]),
            _md("DB7", 1994, 2004, ["Vantage V12", "Volante", "GT"]),
            _md("DB9", 2004, 2016, ["Coupe", "Volante"]),
            _md("DBS", 1967, 1972, ["V8", "Vantage", "Manual"]),
            _md("V8 Vantage", 1977, 2017, ["Coupe", "Roadster", "Manual", "Volante"]),
            _md("Vanquish", 2001, 2018, ["S", "V12", "Volante"]),
        ]),
        _mk("Auburn", "EUA", [
            _md("851 / 852 Boattail Speedster", 1935, 1936, ["Supercharged", "Speedster", "Phaeton"]),
            _md("8-100 / 8-105", 1932, 1934, ["Speedster", "Cabriolet", "Brougham"]),
        ]),
        _mk("Audi", "Alemanha", [
            _md("Quattro", 1980, 1991, ["Ur-Quattro", "Turbo", "20V"]),
            _md("R8", 2008, 2023, ["V8", "V10", "V10 Plus", "Spyder", "Gated Manual"]),
            _md("RS2 / RS4 / RS6", 1994, 2023, ["Avant", "Sedan", "Quattro"]),
            _md("TT", 2000, 2023, ["TT RS", "TTS", "Quattro", "Roadster", "Baseball Optic"]),
        ]),
        _mk("Austin-Healey", "Reino Unido", [
            _md("100", 1953, 1956, ["100-4 BN1", "BN2", "100M Le Mans", "100-6"]),
            _md("3000", 1959, 1967, ["Mk I", "Mk II", "Mk III BJ8", "BT7", "BN7"]),
            _md("Sprite", 1958, 1971, ["Bugeye", "Frogeye", "Mk I", "Mk II"]),
        ]),
        _mk("Bentley", "Reino Unido", [
            _md("Azure", 1995, 2009, ["Convertible", "Mulliner"]),
            _md("Continental", 1952, 2020, ["R-Type", "S1", "S2", "S3", "GT", "GTC"]),
            _md("Mark VI", 1946, 1952, ["Saloon", "Drophead"]),
            _md("S1 / S2 / S3", 1955, 1965, ["Standard Steel", "Continental", "Drophead"]),
            _md("T1 / T2", 1965, 1980, ["Saloon", "Corniche"]),
        ]),
        _mk("BMW", "Alemanha", [
            _md("1600 / 2002", 1966, 1976, ["2002tii", "2002 Turbo", "Roundie", "Cabriolet"], slug="2002"),
            _md("3.0 CS / CSi / CSL", 1968, 1975, ["E9", "2800CS", "3.0CS", "3.0CSi", "Batmobile"], slug="3-0-cs"),
            _md("3 Series", 1977, 2006, ["E21", "E30", "E36", "E46", "325is", "330Ci", "Convertible"]),
            _md("5 Series", 1975, 2003, ["E12", "E28", "E34", "E39", "535is", "540i"]),
            _md("6 Series / 635CSi", 1976, 1989, ["E24", "633CSi", "635CSi", "M6"]),
            _md("8 Series", 1990, 1999, ["E31", "840Ci", "850i", "850CSi"]),
            _md("Isetta", 1955, 1962, ["300", "Microcar", "Sliding Window"]),
            _md("M3", 1987, 2013, ["E30", "E36", "E46", "E92", "Coupe", "Convertible", "Manual"]),
            _md("M5", 1988, 2010, ["E28", "E34", "E39", "E60 V10", "Manual"]),
            _md("Z3", 1996, 2002, ["M Roadster", "M Coupe Clown Shoe", "Roadster"]),
            _md("Z4", 2003, 2016, ["M Roadster", "M Coupe", "3.0si"]),
            _md("Z8", 2000, 2003, ["Roadster", "Alpina"]),
        ]),
        _mk("Buick", "EUA", [
            _md("Century", 1936, 1972, ["Caballero Wagon", "Riviera Hardtop", "Convertible"]),
            _md("Electra", 1959, 1976, ["225", "Deuce and a Quarter", "Convertible", "Hardtop"]),
            _md("GS / Gran Sport", 1965, 1972, ["GS 400", "GS 455", "GSX", "Stage 1", "Convertible"], slug="gran-sport"),
            _md("Invicta", 1959, 1963, ["Convertible", "Bubble Top", "Hardtop"]),
            _md("LeSabre", 1959, 1975, ["Convertible", "Sport Coupe", "Custom"]),
            _md("Regal / Grand National", 1978, 1987, ["Grand National", "GNX", "T-Type", "Turbo"], slug="grand-national"),
            _md("Riviera", 1963, 1973, ["Boattail", "Gran Sport", "GS", "Hardtop Coupe", "Dual Quad 425"]),
            _md("Roadmaster", 1936, 1958, ["Skylark", "Convertible", "Riviera", "Estate Wagon"]),
            _md("Skylark", 1953, 1972, ["GS", "GSX", "Gran Sport", "Convertible", "Custom"]),
            _md("Special", 1936, 1969, ["Convertible", "Coupe", "Deluxe"]),
            _md("Super", 1940, 1958, ["Convertible", "Riviera", "Woodie Wagon"]),
            _md("Wildcat", 1962, 1970, ["Convertible", "Custom", "401 Nailhead", "4-Speed"]),
        ]),
        _mk("Cadillac", "EUA", [
            _md("Allante", 1987, 1993, ["Northstar V8", "Pininfarina", "Convertible"]),
            _md("Brougham", 1987, 1992, ["d'Elegance", "Fleetwood Brougham"]),
            _md("Coupe de Ville", 1949, 1979, ["Hardtop", "Cabriolet", "d'Elegance"]),
            _md("DeVille", 1949, 1976, ["Coupe DeVille", "Sedan DeVille", "Convertible", "Cabriolet"], overrides={"autotrader": "de_ville"}),
            _md("Eldorado", 1953, 1978, ["Biarritz", "Seville", "Brougham", "Convertible", "Hardtop"]),
            _md("Eureka", 1954, 1970, ["Hearse", "Ambulance", "Flower Car", "Commercial Chassis", "Funeral Coach", "Landau"], overrides={
                "classiccars": "hearse", "autotrader": "commercial", "bringatrailer": "hearse", "carscom": "hearse", "streetside": "cadillac", "carsandbids": "cadillac"
            }),
            _md("Fleetwood", 1947, 1976, ["Sixty Special", "Brougham", "Limousine", "75 Series", "Talisman"]),
            _md("LaSalle", 1927, 1940, ["Series 50", "Convertible", "Coupe", "Opera Coupe"]),
            _md("Miller-Meteor / Superior", 1955, 1976, ["Ambulance", "Ecto-1", "Hearse", "Combination", "Crown Royale"], slug="hearse"),
            _md("Series 61", 1939, 1951, ["Fastback", "Sedanette", "Club Coupe"]),
            _md("Series 62", 1940, 1964, ["Convertible", "Coupe", "Hardtop", "Sedan", "Club Coupe"]),
            _md("Series 75", 1936, 1976, ["Fleetwood", "Limousine", "Imperial Sedan"]),
            _md("Seville", 1976, 1985, ["Elegante", "Gucci Edition", "Bustleback"]),
            _md("XLR", 2004, 2009, ["XLR-V", "Supercharged", "Roadster"]),
        ]),
        _mk("Chevrolet", "EUA", [
            _md("150 / 210", 1953, 1957, ["Tri-Five", "2-Door Sedan", "Delray", "Handyman Wagon"], slug="210"),
            _md("3100 / Advance Design", 1947, 1955, ["5-Window", "3-Window", "Thriftmaster", "Short Bed"], slug="3100"),
            _md("Apache", 1958, 1961, ["Cameo", "Fleetside", "Stepside", "Short Bed"]),
            _md("Bel Air", 1950, 1964, ["Tri-Five", "1955", "1956", "1957", "Nomad", "Convertible", "Hardtop", "Bubble Top"]),
            _md("Biscayne", 1958, 1972, ["409", "427", "2-Door Post"]),
            _md("Blazer / K5", 1969, 1991, ["K5", "CST", "Cheyenne", "Silverado", "4x4"], slug="blazer"),
            _md("C10", 1960, 1987, ["Short Bed", "Fleetside", "Stepside", "Custom", "Cheyenne", "Squarebody"], overrides={"carscom": "c-10"}),
            _md("C20 / K10 / K20", 1960, 1987, ["4x4", "Camper Special", "Scottsdale", "Silverado"], slug="k10"),
            _md("Camaro", 1967, 1981, ["SS", "RS", "Z/28", "Yenko", "COPO", "Pace Car", "IROC-Z", "Convertible"]),
            _md("Caprice", 1965, 1996, ["Classic", "Hardtop", "Convertible", "427", "IMPALA SS"]),
            _md("Chevelle", 1964, 1972, ["SS 396", "SS 454", "Malibu", "Convertible", "Sport Coupe", "LS5", "LS6"]),
            _md("Chevy II / Nova", 1962, 1974, ["SS", "Chevy II", "Yenko", "Hardtop", "Coupe", "L79"], slug="nova"),
            _md("Corvair", 1960, 1969, ["Monza", "Corsa Turbo", "Convertible", "Rampside", "Yenko Stinger"]),
            _md("Corvette", 1953, 2019, ["C1", "C2", "C3", "C4", "C5", "C6", "Sting Ray", "Split Window", "Z06", "ZR-1", "427", "Convertible"]),
            _md("El Camino", 1959, 1987, ["SS 396", "SS 454", "Custom", "Conquista"]),
            _md("Fleetline / Styleline", 1941, 1952, ["Aerosedan", "Deluxe", "Fastback", "Convertible"], slug="fleetline"),
            _md("Impala", 1958, 1970, ["SS", "Super Sport", "Convertible", "Hardtop", "Bubble Top", "409", "SS 427"]),
            _md("Malibu", 1964, 1983, ["SS", "Convertible", "Sport Coupe", "Wagon"]),
            _md("Master Deluxe", 1933, 1940, ["Coupe", "Town Sedan", "Street Rod"]),
            _md("Monte Carlo", 1970, 1988, ["SS 454", "SS Aerocoupe", "Custom"]),
            _md("Nomad", 1955, 1961, ["Tri-Five Wagon", "1955", "1956", "1957"]),
            _md("SSR", 2003, 2006, ["6.0L LS2", "6-Speed Manual", "Convertible Pickup"]),
            _md("Suburban", 1947, 1991, ["Carryall", "3-Door", "C10", "K10", "Silverado"]),
        ]),
        _mk("Chrysler", "EUA", [
            _md("300 Letter Series", 1955, 1965, ["C-300", "300B", "300C", "300F", "300G", "300K", "Convertible", "Cross-Ram"], slug="300"),
            _md("Airflow", 1934, 1937, ["Coupe", "Sedan"]),
            _md("Cordoba", 1975, 1983, ["Corinthian Leather", "300", "T-Top"]),
            _md("Imperial", 1955, 1975, ["Crown", "LeBaron", "Convertible", "Ghia"]),
            _md("New Yorker", 1946, 1975, ["Convertible", "Highlander", "Brougham", "Hemi"]),
            _md("Newport", 1961, 1973, ["Convertible", "Custom", "Hardtop"]),
            _md("Town & Country", 1946, 1960, ["Woodie Convertible", "Woodie Sedan", "Wagon"]),
            _md("Windsor", 1939, 1961, ["Convertible", "Highlander", "Club Coupe"]),
        ]),
        _mk("Cord", "EUA", [
            _md("810 / 812", 1936, 1937, ["Phaeton", "Sportsman", "Beverly", "Westchester", "Supercharged"], slug="812"),
            _md("L-29", 1929, 1932, ["Cabriolet", "Brougham", "Phaeton"]),
        ]),
        _mk("Datsun", "Japão", [
            _md("1600 / 2000 Roadster", 1963, 1970, ["SPL311", "SRL311", "Fairlady"], slug="2000"),
            _md("240Z", 1970, 1973, ["Series I", "Fairlady Z", "Manual"]),
            _md("260Z", 1974, 1974, ["Coupe", "2+2"]),
            _md("280Z", 1975, 1978, ["Coupe", "Black Pearl", "Zap Edition"]),
            _md("280ZX", 1979, 1983, ["Turbo", "10th Anniversary", "T-Top"]),
            _md("510", 1968, 1973, ["2-Door", "Wagon", "BRE"]),
            _md("620 Pickup", 1972, 1979, ["Bulletside", "King Cab"], slug="620"),
        ]),
        _mk("DeLorean", "EUA", [
            _md("DMC-12", 1981, 1983, ["5-Speed Manual", "Grooved Hood", "Stainless Steel"]),
        ]),
        _mk("DeSoto", "EUA", [
            _md("Adventurer", 1956, 1960, ["Hemi", "Dual Quad", "Convertible", "Hardtop"]),
            _md("Custom", 1939, 1952, ["Convertible", "Suburban", "Club Coupe"]),
            _md("Firedome", 1952, 1959, ["Hemi V8", "Sportsman", "Convertible"]),
            _md("Fireflite", 1955, 1960, ["Convertible", "Sportsman", "Forward Look"]),
        ]),
        _mk("DeTomaso", "Itália", [
            _md("Mangusta", 1967, 1971, ["302 V8", "Ghia"]),
            _md("Pantera", 1971, 1974, ["Pre-L", "L", "GTS", "GT5", "351 Cleveland"]),
        ]),
        _mk("Dodge", "EUA", [
            _md("Challenger", 1970, 2023, ["R/T", "T/A", "Convertible", "340 Six Pack", "426 Hemi", "440", "SRT Demon", "Hellcat"]),
            _md("Charger", 1966, 1974, ["R/T", "Daytona", "500", "440 Magnum", "426 Hemi", "SE"]),
            _md("Coronet", 1955, 1970, ["R/T", "Super Bee", "500", "Convertible", "440", "Hemi"]),
            _md("D100 / D150 Pickup", 1961, 1993, ["Sweptline", "Lil' Red Express", "Warlock", "Short Bed"], slug="d100"),
            _md("Dart", 1960, 1976, ["GTS", "Swinger 340", "Demon 340", "GT", "Convertible", "Hemi Dart"]),
            _md("Monaco", 1965, 1977, ["500", "Hardtop", "Brougham"]),
            _md("Polara", 1960, 1973, ["500", "Max Wedge", "Convertible", "Hardtop"]),
            _md("Power Wagon", 1946, 1980, ["WM300", "W100", "W200", "4x4", "Macho"]),
            _md("Ramcharger", 1974, 1993, ["4x4", "Removable Top", "SE"]),
            _md("Super Bee", 1968, 1971, ["Six Pack", "383", "440", "Hemi", "A12"]),
            _md("Viper", 1992, 2017, ["RT/10", "GTS", "ACR", "SRT-10"]),
        ]),
        _mk("Duesenberg", "EUA", [
            _md("Model J / SJ", 1928, 1937, ["Murphy", "LeBaron", "Phaeton", "Torpedo"], slug="model-j"),
        ]),
        _mk("Edsel", "EUA", [
            _md("Citation", 1958, 1958, ["Convertible", "Hardtop"]),
            _md("Corsair", 1958, 1959, ["Convertible", "Hardtop"]),
            _md("Pacer", 1958, 1958, ["Convertible", "Hardtop"]),
            _md("Ranger", 1958, 1960, ["Convertible", "Hardtop", "Sedan"]),
        ]),
        _mk("Excalibur", "EUA", [
            _md("Phaeton / Roadster", 1965, 1989, ["Series I", "Series II", "Series III", "SS"], slug="phaeton"),
        ]),
        _mk("Ferrari", "Itália", [
            _md("246 Dino", 1969, 1974, ["GT", "GTS", "Chairs & Flares"], slug="dino"),
            _md("250", 1953, 1964, ["GT Lusso", "GTE", "PF Cabriolet", "SWB"]),
            _md("275", 1964, 1968, ["GTB", "GTS", "GTB/4"]),
            _md("308", 1975, 1985, ["GTB", "GTS", "Quattrovalvole", "Vetroresina"]),
            _md("328", 1985, 1989, ["GTB", "GTS"]),
            _md("330 / 365", 1964, 1973, ["330 GTC", "365 GTB/4 Daytona", "365 GTC/4"], slug="365"),
            _md("348", 1989, 1995, ["tb", "ts", "Spider", "Serie Speciale"]),
            _md("360", 1999, 2005, ["Modena", "Spider", "Challenge Stradale", "Gated Manual"]),
            _md("456 / 550 / 575M", 1994, 2006, ["550 Maranello", "575M", "456 GT", "Manual"], slug="550"),
            _md("458 / 488", 2010, 2019, ["Italia", "Spider", "Speciale", "Pista"], slug="458"),
            _md("F355", 1994, 1999, ["Berlinetta", "GTS", "Spider", "Gated 6-Speed"]),
            _md("F430", 2005, 2009, ["Coupe", "Spider", "Scuderia", "Manual"]),
            _md("Mondial", 1980, 1993, ["Quattrovalvole", "3.2", "t Cabriolet"]),
            _md("Testarossa / 512 TR", 1984, 1996, ["Flying Mirror", "Testarossa", "512 TR", "F512 M"], slug="testarossa"),
        ]),
        _mk("Fiat", "Itália", [
            _md("124 Spider", 1966, 1985, ["Pininfarina", "2000", "Turbo"]),
            _md("500", 1957, 1975, ["Nuova 500", "500F", "500L", "Jolly", "Abarth"]),
            _md("600 / Multipla", 1955, 1969, ["600D", "Multipla", "Jolly"], slug="600"),
            _md("X1/9", 1972, 1988, ["Bertone", "Targa"]),
        ]),
        _mk("Ford", "EUA", [
            _md("Bronco", 1966, 1996, ["First Gen 66-77", "Wagon", "Half Cab", "Roadster", "Ranger", "XLT"]),
            _md("Country Squire", 1950, 1978, ["Woodie Wagon", "10-Passenger", "FE 390", "428"]),
            _md("Crown Victoria / Victoria", 1955, 1957, ["Skyliner Glasstop", "Crown Victoria", "2-Door Hardtop"], slug="crown-victoria"),
            _md("Customline / Crestline", 1952, 1956, ["Sunliner", "Victoria", "Ranch Wagon"], slug="crestline"),
            _md("Deluxe / 1932-1948", 1932, 1948, ["1932 Deuce", "3-Window Coupe", "5-Window", "Roadster", "1940 Coupe", "Woodie"], slug="deluxe"),
            _md("Excursion", 2000, 2005, ["7.3L Powerstroke", "Limited", "4x4"]),
            _md("F-1 / F-100", 1948, 1983, ["F-1", "F-100", "Short Bed", "Stepside", "Styleside", "Ranger"], slug="f-100", overrides={"hemmings": "f100", "classiccars": "f100", "autotrader": "f100", "bringatrailer": "f100"}),
            _md("F-150", 1975, 2004, ["XLT Lariat", "4x4", "SVT Lightning", "FlareSide", "Short Bed"]),
            _md("F-250", 1953, 1979, ["Highboy", "4x4", "Camper Special", "Ranger XLT"]),
            _md("Fairlane", 1955, 1970, ["500", "Sunliner", "Skyliner Retractable", "GT", "GTA", "Thunderbolt", "427"]),
            _md("Falcon", 1960, 1970, ["Sprint", "Futura", "Convertible", "Ranchero", "V8"]),
            _md("GT / GT40", 2005, 2022, ["2005-2006 Heritage", "Supercharged", "Coupe"], slug="gt"),
            _md("Galaxie", 1959, 1974, ["500", "500 XL", "Sunliner", "Starliner", "427", "390", "Convertible"]),
            _md("Gran Torino / Torino", 1968, 1976, ["Talladega", "Cobra", "GT", "Starsky & Hutch", "Fastback", "428 CJ"], slug="torino"),
            _md("LTD", 1965, 1978, ["Convertible", "Brougham", "2-Door Hardtop"]),
            _md("Maverick", 1970, 1977, ["Grabber", "302 V8", "Sprint"]),
            _md("Model A", 1928, 1931, ["Roadster", "Phaeton", "Coupe", "Tudor", "Pickup", "Woodie"]),
            _md("Model T", 1909, 1927, ["Touring", "Runabout", "Coupe", "Depot Hack", "Speedster"]),
            _md("Mustang", 1964, 2024, ["Fastback", "Mach 1", "Boss 302", "Boss 429", "Convertible", "GT", "K-Code", "Fox Body", "SVT Cobra"]),
            _md("Pinto", 1971, 1980, ["Cruising Wagon", "Runabout"]),
            _md("Ranchero", 1957, 1979, ["GT", "500", "Squire", "390", "428 Cobra Jet"]),
            _md("Thunderbird", 1955, 2005, ["1955-1957 Baby Bird", "Sports Roadster", "Convertible", "Landau", "Bullet Bird"]),
        ]),
        _mk("GMC", "EUA", [
            _md("100 / 150 Pickup", 1947, 1959, ["5-Window", "Blue Chip", "Suburban", "Stepside"], slug="100"),
            _md("C15 / C1500 / Sierra", 1960, 1987, ["Short Bed", "Sierra Grande", "High Sierra", "4x4"], slug="sierra"),
            _md("Caballero / Sprint", 1971, 1987, ["SP", "Laredo", "Diablo"], slug="sprint"),
            _md("Jimmy", 1970, 1991, ["K5", "Sierra Classic", "4x4", "Removable Top"]),
            _md("Syclone / Typhoon", 1991, 1993, ["AWD Turbo", "Syclone", "Typhoon"], slug="syclone"),
        ]),
        _mk("Honda", "Japão", [
            _md("Civic", 1973, 2000, ["CVCC", "CRX Si", "Si", "Hatchback"]),
            _md("Prelude", 1979, 2001, ["Si", "SH", "VTEC"]),
            _md("S2000", 2000, 2009, ["AP1", "AP2", "CR Club Racer", "6-Speed"]),
            _md("S600 / S800", 1964, 1970, ["Roadster", "Coupe"], slug="s800"),
        ]),
        _mk("Hudson", "EUA", [
            _md("Commodore", 1941, 1952, ["Eight", "Convertible", "Coupe"]),
            _md("Hornet", 1951, 1957, ["Twin H-Power", "Hollywood", "Club Coupe", "Convertible"]),
            _md("Super Six / Terraplane", 1933, 1950, ["Coupe", "Convertible", "Pickup"], slug="terraplane"),
        ]),
        _mk("Hummer", "EUA", [
            _md("H1", 1992, 2006, ["Alpha", "Wagon", "Slantback", "Open Top", "Turbo Diesel"]),
        ]),
        _mk("International Harvester", "EUA", [
            _md("Scout 80 / 800", 1961, 1971, ["4x4", "Half Cab", "Roadster", "800A", "800B"], slug="scout"),
            _md("Scout II", 1971, 1980, ["Terra", "Traveler", "Rallye", "SSII", "345 V8"]),
            _md("Travelall / Pickup", 1953, 1975, ["R-110", "Travelette", "Travelall", "4x4"], slug="travelall"),
        ], overrides={"hemmings": "international", "classiccars": "international", "bringatrailer": "international"}),
        _mk("Jaguar", "Reino Unido", [
            _md("E-Type", 1961, 1974, ["Series 1 3.8", "Series 1 4.2", "Series 2", "Series 3 V12", "OTS Roadster", "FHC Coupe"], overrides={"autotrader": "e_type"}),
            _md("Mark II", 1959, 1967, ["3.8L", "3.4L", "4-Speed Overdrive"]),
            _md("XJ6 / XJ12", 1968, 1992, ["Series I", "Series II", "Series III", "XJ6C Coupe"], slug="xj6"),
            _md("XJS", 1975, 1996, ["V12", "Convertible", "Coupe"]),
            _md("XK8 / XKR", 1997, 2006, ["XKR Supercharged", "Convertible", "Coupe"], slug="xk8"),
            _md("XK120", 1948, 1954, ["OTS Roadster", "FHC", "DHC", "SE"]),
            _md("XK140", 1954, 1957, ["MC", "OTS Roadster", "DHC", "FHC"]),
            _md("XK150", 1957, 1961, ["3.8S", "Roadster", "DHC", "FHC"]),
        ]),
        _mk("Jeep", "EUA", [
            _md("CJ-2A / CJ-3A / CJ-3B", 1945, 1964, ["Willys", "Flatfender", "4x4"], slug="cj"),
            _md("CJ-5", 1955, 1983, ["Renegade", "Golden Eagle", "AMC 304 V8", "Dauntless V6"]),
            _md("CJ-7", 1976, 1986, ["Laredo", "Renegade", "Golden Eagle", "4x4"]),
            _md("CJ-8 Scrambler", 1981, 1986, ["Laredo", "Renegade", "Half Cab"], slug="scrambler"),
            _md("Cherokee", 1974, 2001, ["SJ Chief", "XJ Classic", "2-Door", "4x4"]),
            _md("Commando / Jeepster", 1948, 1973, ["VJ Jeepster", "C101 Jeepster Commando", "Convertible"], slug="jeepster"),
            _md("Gladiator / J-Series", 1962, 1988, ["J10", "J20", "Honcho", "Thriftside"], slug="j10"),
            _md("Grand Wagoneer / Wagoneer", 1963, 1991, ["Woodgrain", "Final Edition", "360 V8", "4x4"], slug="grand-wagoneer"),
            _md("Wrangler", 1987, 2006, ["YJ", "TJ", "Rubicon", "Unlimited LJ", "Sahara"]),
        ]),
        _mk("Kaiser", "EUA", [
            _md("Darrin", 1954, 1954, ["161 Roadster", "Sliding Doors", "Fiberglass"]),
            _md("Manhattan / Henry J", 1951, 1955, ["Supercharged", "Dragon", "Corsair"], slug="manhattan"),
        ]),
        _mk("Lamborghini", "Itália", [
            _md("Countach", 1974, 1990, ["LP400", "LP5000 QV", "25th Anniversary"]),
            _md("Diablo", 1990, 2001, ["VT", "SV", "Roadster", "6.0"]),
            _md("Espada / Jarama / Urraco", 1968, 1979, ["V12", "Series II", "Bertone"], slug="espada"),
            _md("Gallardo", 2004, 2014, ["Coupe", "Spyder", "Superleggera", "Gated Manual"]),
            _md("Huracan", 2015, 2023, ["LP610-4", "Performante", "EVO", "STO"]),
            _md("Jalpa", 1981, 1988, ["Targa", "V8"]),
            _md("Miura", 1966, 1973, ["P400", "P400 S", "P400 SV"]),
            _md("Murcielago", 2002, 2010, ["LP640", "Roadster", "Gated Manual"]),
        ]),
        _mk("Lancia", "Itália", [
            _md("Aurelia / Flaminia", 1950, 1970, ["B20 GT", "B24 Spider", "Zagato"], slug="aurelia"),
            _md("Delta Integrale", 1987, 1994, ["HF Integrale", "16V", "Evoluzione I", "Evo II"], slug="delta"),
            _md("Fulvia", 1965, 1976, ["Coupe", "1.3S", "1.6 HF", "Zagato"]),
            _md("Scorpion / Montecarlo", 1975, 1981, ["Targa", "Pininfarina"], slug="scorpion"),
        ]),
        _mk("Land Rover", "Reino Unido", [
            _md("Defender 90 / 110", 1983, 1997, ["NAS Defender 90", "NAS 110", "Soft Top", "Station Wagon", "Tdi"], slug="defender"),
            _md("Range Rover Classic", 1970, 1995, ["2-Door", "County LWB", "SWB"], slug="range-rover"),
            _md("Series I / II / IIA / III", 1948, 1984, ["88 SWB", "109 LWB", "Tropical Roof", "Safari"], slug="series-iia"),
        ]),
        _mk("Lexus", "Japão", [
            _md("LC 500", 2018, 2024, ["V8 Coupe", "Convertible"]),
            _md("LFA", 2012, 2012, ["V10"]),
            _md("LS 400", 1990, 2000, ["UCF10", "UCF20", "V8"]),
            _md("LX 450 / LX 470", 1996, 2007, ["Triple Locked", "4x4"], slug="lx-470"),
            _md("SC 300 / SC 400", 1992, 2000, ["2JZ", "5-Speed Manual", "V8"], slug="sc-400"),
        ]),
        _mk("Lincoln", "EUA", [
            _md("Capri / Premiere", 1952, 1960, ["Convertible", "Hardtop Coupe"], slug="premiere"),
            _md("Continental", 1940, 1979, ["1961-1969 Suicide Doors", "Convertible", "Coupe", "Sedan", "Town Coupe"]),
            _md("Continental Mark II / III / IV / V", 1956, 1979, ["Mark II", "Mark III", "Mark IV", "Mark V", "Collector's Series"], slug="mark-iv"),
            _md("Town Car", 1981, 2011, ["Signature", "Cartier", "Executive"]),
            _md("Zephyr", 1936, 1942, ["3-Window Coupe", "Convertible", "V12"]),
        ]),
        _mk("Lotus", "Reino Unido", [
            _md("Elan", 1962, 1975, ["S1", "S2", "S3", "S4", "Sprint", "+2"]),
            _md("Elise / Exige", 2005, 2011, ["Sport", "SC", "Exige S"], slug="elise"),
            _md("Esprit", 1976, 2004, ["S1", "Turbo", "SE", "S4s", "V8 Twin-Turbo"]),
            _md("Europa", 1966, 1975, ["Twin Cam", "Special", "JPS"]),
            _md("Seven", 1957, 1973, ["Series 2", "Series 3", "Twin Cam"]),
        ]),
        _mk("Maserati", "Itália", [
            _md("3500 GT / Sebring / Mistral", 1957, 1970, ["Touring", "Vignale", "Spyder"], slug="3500-gt"),
            _md("Bora / Merak", 1971, 1983, ["Bora 4.9", "Merak SS"], slug="bora"),
            _md("Ghibli", 1967, 1973, ["4.7", "4.9 SS", "Spyder"]),
            _md("GranTurismo", 2008, 2019, ["S", "MC", "Convertible"]),
            _md("Indy / Mexico / Khamsin", 1966, 1982, ["V8", "Manual"], slug="khamsin"),
            _md("Quattroporte", 1963, 2013, ["Series I", "Series III", "Sport GT S"]),
        ]),
        _mk("Mazda", "Japão", [
            _md("Cosmo", 1967, 1972, ["110S", "Rotary"]),
            _md("MX-5 Miata", 1990, 2005, ["NA 1990-1997", "NB", "M Edition", "Mazdaspeed", "Hardtop"], slug="mx-5-miata"),
            _md("RX-3 / RX-4", 1971, 1978, ["Coupe", "Rotary", "SP"], slug="rx-3"),
            _md("RX-7", 1979, 1995, ["FB", "FC Turbo II", "FD Twin-Turbo", "R1", "R2", "GSL-SE"]),
        ]),
        _mk("McLaren", "Reino Unido", [
            _md("570S / 600LT", 2016, 2021, ["Spider", "Coupe", "600LT"], slug="570s"),
            _md("720S", 2018, 2023, ["Coupe", "Spider", "Performance"]),
            _md("MP4-12C / 650S", 2012, 2017, ["Coupe", "Spider"], slug="650s"),
        ]),
        _mk("Mercedes-Benz", "Alemanha", [
            _md("190E", 1984, 1993, ["2.3-16 Cosworth", "2.5-16", "5-Speed"]),
            _md("190SL", 1955, 1963, ["Roadster", "Hardtop", "Solex"]),
            _md("220S / 220SE", 1956, 1965, ["Ponton", "W111 Heckflosse", "Cabriolet", "Coupe"], slug="220s"),
            _md("230SL / 250SL / 280SL Pagoda", 1963, 1971, ["W113 Pagoda", "280SL", "230SL", "250SL", "4-Speed Manual"], slug="280sl"),
            _md("280SE / 300SEL", 1968, 1973, ["W108", "W109", "280SE 3.5 Cabriolet", "280SE 3.5 Coupe", "300SEL 6.3", "4.5 V8"], slug="280se"),
            _md("300CD / 300D / 300TD", 1977, 1985, ["W123", "Turbo Diesel", "Wagon", "Coupe"], slug="300td"),
            _md("300SL", 1954, 1963, ["Gullwing", "Roadster", "Rudge Wheels"]),
            _md("380SL / 450SL / 560SL", 1972, 1989, ["R107", "560SL", "450SL", "380SL", "Hardtop"], slug="560sl"),
            _md("500E / E500", 1992, 1994, ["W124 Porsche-Built", "V8"], slug="500e"),
            _md("500SEC / 560SEC / 560SEL", 1982, 1991, ["C126 Coupe", "W126", "AMG"], slug="560sec"),
            _md("G-Class / G500 / G55", 1979, 2018, ["W460", "W463", "Cabriolet", "SWB", "G55 AMG", "G63"], slug="g-class"),
            _md("SL-Class", 1954, 2012, ["R129 SL500", "SL600 V12", "SL55 AMG", "Silver Arrow"], overrides={"autotrader": "sl_class"}),
        ]),
        _mk("Mercury", "EUA", [
            _md("Comet", 1960, 1977, ["Caliente", "Cyclone", "S-22", "Convertible", "GT"]),
            _md("Cougar", 1967, 1973, ["XR-7", "Eliminator", "GT", "GT-E", "Convertible", "Boss 302", "428 CJ"]),
            _md("Cyclone", 1964, 1971, ["Spoiler", "GT", "CJ 428", "429 Super Cobra Jet"]),
            _md("Eight / Custom", 1939, 1951, ["1949-1951 Lead Sled", "Club Coupe", "Convertible", "Woodie"], slug="eight"),
            _md("Marauder", 1963, 2004, ["S-55", "Fastback", "390", "428", "2003-2004"]),
            _md("Monterey / Montclair / Park Lane", 1952, 1968, ["Sun Valley", "Convertible", "Breezeway", "Turnpike Cruiser"], slug="monterey"),
        ]),
        _mk("MG", "Reino Unido", [
            _md("MGA", 1955, 1962, ["1500", "1600", "Twin Cam", "Roadster", "Coupe"]),
            _md("MGB", 1962, 1980, ["Chrome Bumper", "MGB GT", "Roadster", "Overdrive", "V8"]),
            _md("MGC", 1967, 1969, ["Roadster", "GT", "6-Cylinder"]),
            _md("Midget", 1961, 1979, ["Mk I", "Mk II", "Mk III", "Chrome Bumper"]),
            _md("TC / TD / TF", 1945, 1955, ["MG TC", "MG TD", "MG TF 1500"], slug="td"),
        ]),
        _mk("Mini", "Reino Unido", [
            _md("Classic Mini / Cooper S", 1959, 2000, ["Mk I", "Cooper S", "1275", " Austin Seven", "Countryman Woodie"], slug="cooper"),
        ]),
        _mk("Mitsubishi", "Japão", [
            _md("3000GT", 1991, 1999, ["VR-4 Twin Turbo", "Spyder", "AWD"]),
            _md("Lancer Evolution", 2003, 2015, ["Evo VIII", "Evo IX MR", "Evo X"], slug="lancer-evolution"),
            _md("Montero / Pajero", 1983, 2000, ["2-Door", "RS", "SR", "4x4"], slug="montero"),
        ]),
        _mk("Morgan", "Reino Unido", [
            _md("4/4 & Plus 4", 1950, 2005, ["2-Seater", "4-Seater", "Roadster"], slug="plus-4"),
            _md("Plus 8", 1968, 2004, ["Rover V8", "Roadster"]),
        ]),
        _mk("Nissan", "Japão", [
            _md("240SX", 1989, 1998, ["S13", "S14", "SE", "Manual"]),
            _md("300ZX", 1984, 1996, ["Z31", "Z32 Twin Turbo", "Slicktop", "5-Speed"]),
            _md("GT-R", 2009, 2024, ["R35", "Black Edition", "NISMO", "Track Edition"]),
            _md("Patrol", 1960, 1997, ["60 Series", "GQ", "4x4"]),
            _md("Skyline", 1969, 2001, ["Hakosuka", "Kenmeri", "R32 GT-R", "R33 GT-R", "R34 GT-R"]),
        ]),
        _mk("Oldsmobile", "EUA", [
            _md("442", 1964, 1972, ["W-30", "Hurst/Olds", "Convertible", "Hardtop", "Holiday Coupe", "4-Speed"]),
            _md("88 / Dynamic 88 / Super 88", 1949, 1970, ["Rocket 88", "Super 88", "Delta 88", "Convertible", "Holiday"], slug="88"),
            _md("98 / Ninety-Eight", 1941, 1976, ["Starfire", "Convertible", "Holiday Coupe", "Luxury Sedan"], slug="98"),
            _md("Cutlass", 1961, 1988, ["Supreme", "S", "Salon", "Hurst/Olds", "Convertible", "Holiday"]),
            _md("Starfire", 1954, 1966, ["Convertible", "Hardtop Coupe", "394 V8"]),
            _md("Toronado", 1966, 1978, ["First Gen 66-70", "GT", "W-34", "Hidden Headlights"]),
            _md("Vista Cruiser", 1964, 1972, ["Glass Roof Wagon", "455"]),
        ]),
        _mk("Packard", "EUA", [
            _md("Caribbean", 1953, 1956, ["Convertible", "Hardtop", "Tri-Tone"]),
            _md("Clipper / Custom Eight", 1941, 1956, ["Club Sedan", "Touring", "Super"], slug="clipper"),
            _md("One-Twenty / Super Eight / Twelve", 1930, 1942, ["Convertible Victoria", "Coupe Roadster", "Phaeton", "Darrin"], slug="super-eight"),
            _md("Patrician / 400", 1951, 1956, ["Hardtop", "V8"], slug="patrician"),
        ]),
        _mk("Plymouth", "EUA", [
            _md("Barracuda / 'Cuda", 1964, 1974, ["'Cuda", "AAR 'Cuda", "Formula S", "Fastback", "Convertible", "340", "440+6", "Hemi"], slug="barracuda"),
            _md("Belvedere", 1954, 1970, ["GTX", "II", "Convertible", "426 Max Wedge", "Hemi"]),
            _md("Duster", 1970, 1976, ["340", "360", "Twister", "4-Speed"]),
            _md("Fury / Sport Fury", 1956, 1974, ["Christine 1958", "Sport Fury", "GT", "Sonoramic", "Convertible"], slug="fury"),
            _md("GTX", 1967, 1971, ["440 Super Commando", "440+6", "426 Hemi", "Convertible", "Hardtop"]),
            _md("Prowler", 1997, 2001, ["Roadster", "Prowler Purple"]),
            _md("Road Runner", 1968, 1974, ["Superbird", "Air Grabber", "383", "440+6", "426 Hemi", "Coupe"]),
            _md("Satellite", 1965, 1974, ["Sebring Plus", "Sport Satellite", "Convertible", "383"]),
            _md("Suburban / Savoy / Cranbrook", 1949, 1964, ["Coupe", "Convertible", "Wagon"], slug="savoy"),
            _md("Valiant", 1960, 1976, ["Signet", "Scamp", "Convertible"]),
        ]),
        _mk("Pontiac", "EUA", [
            _md("Bonneville", 1957, 1970, ["Fuel Injection", "Tri-Power", "Convertible", "Brougham", "8-Lug"]),
            _md("Catalina", 1959, 1970, ["2+2", "Super Duty 421", "Ventura", "Convertible", "Bubble Top"]),
            _md("Chieftain / Star Chief", 1949, 1958, ["Safari Wagon", "Convertible", "Catalina Hardtop"], slug="star-chief"),
            _md("Fiero", 1984, 1988, ["GT", "Formula", "V6", "5-Speed"]),
            _md("Firebird / Trans Am", 1967, 2002, ["Trans Am", "Formula 400", "Ram Air", "Super Duty 455", "Bandit SE", "WS6", "Convertible"], slug="firebird"),
            _md("GTO", 1964, 1974, ["The Judge", "Tri-Power 389", "Ram Air III", "Ram Air IV", "Convertible", "Hardtop", "4-Speed"]),
            _md("Grand Prix", 1962, 1972, ["SJ", "421", "428", "8-Lug", "Model J"]),
            _md("LeMans / Tempest", 1961, 1972, ["Sport", "Convertible", "Sprint OHC-6", "GT-37"], slug="lemans"),
            _md("Solstice", 2006, 2009, ["GXP Turbo", "Coupe", "Roadster"]),
        ]),
        _mk("Porsche", "Alemanha", [
            _md("356", 1950, 1965, ["Pre-A", "356A", "356B", "356C", "SC", "Speedster", "Cabriolet", "Coupe"]),
            _md("911", 1965, 2024, ["SWB", "911T", "911E", "911S", "Carrera", "SC", "964", "993", "996", "997", "991", "GT3", "Targa", "Cabriolet"]),
            _md("911 Turbo / 930", 1975, 2020, ["930 Turbo", "964 Turbo", "993 Twin-Turbo", "996 Turbo", "997 Turbo"], slug="930"),
            _md("912", 1965, 1976, ["Coupe", "Targa", "Soft Window Targa", "912E"]),
            _md("914", 1970, 1976, ["914/6", "2.0L", "Targa"]),
            _md("924 / 944 / 968", 1977, 1995, ["944 Turbo", "944 S2", "968 Coupe", "968 Cabriolet"], slug="944"),
            _md("928", 1978, 1995, ["928S", "S4", "GT", "GTS", "Pasha"]),
            _md("Boxster", 1997, 2024, ["986", "987", "981", "Spyder", "Boxster S"]),
            _md("Carrera GT", 2004, 2005, ["V10", "6-Speed"]),
            _md("Cayman", 2006, 2024, ["Cayman S", "Cayman R", "GT4"]),
        ]),
        _mk("Rolls-Royce", "Reino Unido", [
            _md("Corniche", 1971, 1995, ["Convertible", "Coupe", "Mulliner Park Ward"]),
            _md("Phantom", 1925, 2020, ["Phantom I", "Phantom II", "Phantom V", "Drophead"]),
            _md("Silver Cloud", 1955, 1966, ["Cloud I", "Cloud II", "Cloud III", "Drophead"]),
            _md("Silver Dawn / Silver Wraith", 1946, 1959, ["Saloon", "Drophead", "Hooper"], slug="silver-dawn"),
            _md("Silver Shadow / Silver Spur", 1965, 1998, ["Shadow I", "Shadow II", "Silver Spirit"], slug="silver-shadow"),
        ]),
        _mk("Shelby", "EUA", [
            _md("Cobra", 1962, 1967, ["289", "427 S/C", "CSX4000", "Continuation", "Roadster"]),
            _md("GT350", 1965, 1970, ["Fastback", "Hertz GT350H", "Convertible", "4-Speed"]),
            _md("GT500", 1967, 1970, ["KR King of the Road", "428 Police Interceptor", "Fastback", "Convertible"]),
            _md("Series 1", 1999, 1999, ["Roadster", "Supercharged"]),
        ]),
        _mk("Studebaker", "EUA", [
            _md("Avanti", 1963, 1964, ["R1", "R2 Supercharged", "4-Speed"]),
            _md("Champion / Commander", 1939, 1958, ["Starlight Coupe", "Bullet Nose", "Convertible", "Starliner"], slug="champion"),
            _md("Golden Hawk / Silver Hawk / GT Hawk", 1956, 1964, ["Golden Hawk Supercharged", "Gran Turismo Hawk", "Flight Hawk"], slug="hawk"),
            _md("Lark", 1959, 1966, ["Daytona", "Regal", "Convertible", "R2"]),
            _md("M-Series / Champ Pickup", 1941, 1964, ["2R", "3R", "Transtar", "Champ"], slug="pickup"),
        ]),
        _mk("Subaru", "Japão", [
            _md("BRAT", 1978, 1987, ["4WD", "Jump Seats", "T-Top"]),
            _md("Impreza WRX STI", 2004, 2021, ["Blobeye", "Hawkeye", "22B", "STI"], slug="wrx"),
            _md("SVX", 1992, 1997, ["AWD", "Flat-6"]),
        ]),
        _mk("Sunbeam", "Reino Unido", [
            _md("Alpine", 1959, 1968, ["Series I-V", "Roadster"]),
            _md("Tiger", 1964, 1967, ["Mk IA", "Mk II", "260 V8", "289 V8"]),
        ]),
        _mk("Toyota", "Japão", [
            _md("2000GT", 1967, 1970, ["Coupe"]),
            _md("4Runner", 1984, 2002, ["1st Gen Removable Top", "SR5", "3rd Gen 4x4"]),
            _md("Celica", 1971, 1999, ["1st Gen Liftback", "GT", "All-Trac Turbo"]),
            _md("Corolla AE86", 1984, 1987, ["GT-S", "Trueno", "Twin Cam"], slug="corolla"),
            _md("Land Cruiser", 1960, 1997, ["FJ40", "FJ43", "FJ45 Pickup", "FJ55", "FJ60", "FJ62", "FZJ80"]),
            _md("MR2", 1985, 2005, ["AW11 Supercharged", "SW20 Turbo", "Spyder"]),
            _md("Pickup / Hilux", 1972, 1995, ["4x4", "SR5", "XtraCab", "Marty McFly"], slug="pickup"),
            _md("Supra", 1979, 2002, ["MkII", "MkIII Turbo", "MkIV A80 Twin-Turbo", "6-Speed", "Targa"]),
        ]),
        _mk("Triumph", "Reino Unido", [
            _md("GT6", 1966, 1973, ["Mk I", "Mk II", "Mk III", "Fastback"]),
            _md("Spitfire", 1962, 1980, ["Mk I-IV", "1500", "Overdrive"]),
            _md("Stag", 1970, 1977, ["V8 Roadster", "Hardtop"]),
            _md("TR3 / TR3A", 1955, 1962, ["Small Mouth", "TR3A", "Overdrive"], slug="tr3"),
            _md("TR4 / TR4A / TR250", 1961, 1968, ["IRS", "Surrey Top", "TR250"], slug="tr4"),
            _md("TR6", 1969, 1976, ["Overdrive", "Redline Tires", "Hardtop"]),
        ]),
        _mk("Volkswagen", "Alemanha", [
            _md("Beetle / Fusca", 1949, 1979, ["Split Window", "Oval Window", "Sunroof", "Super Beetle Convertible"], slug="beetle"),
            _md("Bus / Type 2 / Kombi", 1950, 1991, ["23-Window Samba", "21-Window", "15-Window", "Westfalia Camper", "Single Cab", "Double Cab", "Vanagon Syncro"], slug="bus", overrides={"hemmings": "transporter", "classiccars": "bus", "bringatrailer": "transporter"}),
            _md("Golf / Rabbit GTI", 1975, 2004, ["Mk1 Rabbit GTI", "Mk2 GTI 16V", "Cabriolet", "R32"], slug="golf"),
            _md("Karmann Ghia", 1956, 1974, ["Lowlight", "Convertible", "Coupe"]),
            _md("Scirocco / Corrado", 1975, 1995, ["16V", "G60", "VR6"], slug="corrado"),
            _md("Thing / Type 181", 1973, 1974, ["Convertible", "Acapulco"], slug="thing"),
        ]),
        _mk("Volvo", "Suécia", [
            _md("122S Amazon", 1956, 1970, ["2-Door", "Wagon", "Overdrive"], slug="122"),
            _md("240", 1975, 1993, ["242 Turbo", "245 Wagon", "Classic"]),
            _md("P1800", 1961, 1973, ["1800S", "1800E", "1800ES Sportwagon"]),
            _md("PV444 / PV544", 1947, 1965, ["Sport", "B18"], slug="pv544"),
        ]),
        _mk("Willys", "EUA", [
            _md("Americar / Model 77", 1933, 1942, ["1941 Coupe", "Gasser", "Pickup"], slug="americar"),
            _md("Jeepster", 1948, 1950, ["VJ Phaeton", "Overdrive"]),
            _md("MB / GPW Military Jeep", 1941, 1945, ["WWII Jeep", "4x4"], slug="mb"),
            _md("Station Wagon / Pickup", 1946, 1964, ["4x4 Utility Wagon", "Pickup"], slug="wagon"),
        ]),
    ],
    key=lambda m: m["canonical_name"].lower(),
)

PORTAL_RULES: list[dict[str, Any]] = [
    {
        "portal_id": "ebay",
        "portal_name": "eBay Motors",
        "category_scope": "Category 6001 (Cars & Trucks)",
        "filter_hierarchy": "Marca (Make) > Modelo (Model) > Versão/Trim > Ano (Year)",
        "endpoint_type": "URL Search Query",
        "url_template": "https://www.ebay.com/sch/6001/i.html?_nkw={year}+{make}+{model}+{trim}&_sacat=6001&_udlo={price_min}&_udhi={price_max}&_stpos={zip}&_fcid=1&LH_PrefLoc=1",
        "param_make": "_nkw ou /Make_Name",
        "param_model": "_nkw ou Model={model}",
        "param_trim": "_nkw ou Submodel={trim}",
        "param_year": "_nkw ou Year_Min/Year_Max",
        "param_price_min": "_udlo",
        "param_price_max": "_udhi",
        "param_zip": "_stpos",
        "notes": "LH_PrefLoc=1 restringe aos EUA (Nationwide) eliminando peças importadas; _udlo e _udhi aplicam o slider $1–$1M.",
    },
    {
        "portal_id": "hemmings",
        "portal_name": "Hemmings Classifieds",
        "category_scope": "Classifieds & Auctions Cars For Sale",
        "filter_hierarchy": "Marca (Make Slug) > Modelo (Model Slug) > Ano (Year) > Versão/Keywords (q)",
        "endpoint_type": "Hierarchical URL Path + Query",
        "url_template": "https://www.hemmings.com/classifieds/cars-for-sale/{make_slug}/{model_slug}/{year}?q={keywords}&price_min={price_min}&price_max={price_max}",
        "param_make": "Path: /{make_slug}/",
        "param_model": "Path: /{model_slug}/ (ou all-models)",
        "param_trim": "Query: ?q={keywords}",
        "param_year": "Path: /{year} ou ?year_min=&year_max=",
        "param_price_min": "price_min",
        "param_price_max": "price_max",
        "param_zip": "zip",
        "notes": "Hierarquia estrita no path da URL; modelos desconhecidos utilizam all-models com o termo em ?q=",
    },
    {
        "portal_id": "classiccars",
        "portal_name": "ClassicCars.com",
        "category_scope": "Classic & Collector Car Listings",
        "filter_hierarchy": "Ano (Year / Range) > Marca (Make Slug) > Modelo (Model Slug) > Versão",
        "endpoint_type": "Hierarchical URL Path",
        "url_template": "https://classiccars.com/listings/find/{year_range}/{make_slug}/{model_slug}",
        "param_make": "Path: /{make_slug}",
        "param_model": "Path: /{model_slug}",
        "param_trim": "Path: /{model_slug}/{trim} ou ?q=",
        "param_year": "Path: /{year} ou /{ymin}-{ymax}",
        "param_price_min": "price_min",
        "param_price_max": "price_max",
        "param_zip": "zip",
        "notes": "Aceita faixas de ano diretas no primeiro segmento da URL (ex: 1967-1968/ford/mustang).",
    },
    {
        "portal_id": "autotrader",
        "portal_name": "Autotrader Classics",
        "category_scope": "Classics on Autotrader",
        "filter_hierarchy": "Ano > Marca_Modelo (Slug Composto) > Versão/Keywords",
        "endpoint_type": "Hierarchical URL Path + Query",
        "url_template": "https://classics.autotrader.com/classic-cars-for-sale/{year}-{make}_{model}-for-sale?keyword={trim}",
        "param_make": "Segmento: {make}",
        "param_model": "Segmento composto: {make}_{model}",
        "param_trim": "Query: keyword={trim}",
        "param_year": "Prefixo: {year}- ou start_year / end_year",
        "param_price_min": "price_min",
        "param_price_max": "price_max",
        "param_zip": "zip",
        "notes": "Gera estado em window.__PRELOADED_STATE__ com dados estruturados dos anúncios.",
    },
    {
        "portal_id": "bringatrailer",
        "portal_name": "Bring a Trailer (BaT)",
        "category_scope": "Curated Auctions & Historical Market",
        "filter_hierarchy": "Marca > Categoria/Modelo > Era/Ano > Versão",
        "endpoint_type": "Search Query + Category Pages",
        "url_template": "https://bringatrailer.com/auctions/?search={year}+{make}+{model}+{trim}",
        "param_make": "Search query ou /{make}/",
        "param_model": "Search query ou /{make}/{model}/",
        "param_trim": "Search query",
        "param_year": "Search query ou era[]={decade}",
        "param_price_min": "N/A (leilão)",
        "param_price_max": "N/A (leilão)",
        "param_zip": "N/A",
        "notes": "BaT opera em modelo de leilão em tempo real; a query de busca agrega ano, marca, modelo e versão.",
    },
    {
        "portal_id": "classiccom",
        "portal_name": "Classic.com",
        "category_scope": "Classic & Collector Car Market Aggregator",
        "filter_hierarchy": "Marca (Make Slug) > Modelo (Model Slug) > Geração/Ano > Versão",
        "endpoint_type": "Search Query + Market Taxonomy",
        "url_template": "https://www.classic.com/search?q={year}+{make}+{model}+{trim}&for_sale=true",
        "param_make": "Query q={make} ou /m/{make}/",
        "param_model": "Query q={model} ou /m/{make}/{model}/",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year} ou year_min/year_max",
        "param_price_min": "price_min",
        "param_price_max": "price_max",
        "param_zip": "location",
        "notes": "Agrega leilões e classificados verificados; parâmetro for_sale=true filtra apenas veículos ativos à venda.",
    },
    {
        "portal_id": "carscom",
        "portal_name": "Cars.com",
        "category_scope": "National Used & Classic Inventory",
        "filter_hierarchy": "Marca (makes[]) > Modelo (models[]) > Ano (year_min/year_max) > Versão (keyword)",
        "endpoint_type": "Structured Facet Query",
        "url_template": "https://www.cars.com/shopping/results/?makes[]={make_slug}&models[]={make_slug}-{model_slug}&year_min={year_min}&year_max={year_max}&list_price_min={price_min}&list_price_max={price_max}&zip={zip}&maximum_distance=all&keyword={trim}",
        "param_make": "makes[]={make_slug}",
        "param_model": "models[]={make_slug}-{model_slug}",
        "param_trim": "keyword={trim} ou trims[]=",
        "param_year": "year_min & year_max",
        "param_price_min": "list_price_min",
        "param_price_max": "list_price_max",
        "param_zip": "zip",
        "notes": "Exige slug composto marca-modelo no parâmetro models[] (ex: ford-mustang, chevrolet-corvette).",
    },
    {
        "portal_id": "cargurus",
        "portal_name": "CarGurus",
        "category_scope": "Used & Classic Cars Nationwide",
        "filter_hierarchy": "Marca (Make) > Modelo (Model Entity) > Ano (startYear/endYear) > Preço",
        "endpoint_type": "Inventory Listing Search + JSON Hydration",
        "url_template": "https://www.cargurus.com/Cars/inventorylisting/viewDetailsFilterViewInventoryListing.action?zip={zip}&distance=50000&startYear={year_min}&endYear={year_max}&minPrice={price_min}&maxPrice={price_max}&searchText={make}+{model}+{trim}",
        "param_make": "searchText={make} ou selectedEntity",
        "param_model": "searchText={model} ou entitySelectingHelper.selectedEntity",
        "param_trim": "searchText={trim}",
        "param_year": "startYear & endYear",
        "param_price_min": "minPrice",
        "param_price_max": "maxPrice",
        "param_zip": "zip",
        "notes": "Permite busca nacional (distance=50000) combinando intervalo de anos (startYear/endYear) e faixa de preço.",
    },
    {
        "portal_id": "streetside",
        "portal_name": "Streetside Classics",
        "category_scope": "Consignment Classic Car Showrooms (6 US Hubs)",
        "filter_hierarchy": "Marca (Make Slug) > Modelo (Model Slug) > Ano (year_min/year_max) > Versão (q)",
        "endpoint_type": "Showroom Inventory Filter",
        "url_template": "https://www.streetsideclassics.com/vehicles?q={year}+{make}+{model}+{trim}",
        "param_make": "make={make_slug} ou q={make}",
        "param_model": "model={model_slug} ou q={model}",
        "param_trim": "q={trim}",
        "param_year": "year_min & year_max ou q={year}",
        "param_price_min": "price_min",
        "param_price_max": "price_max",
        "param_zip": "showroom location (Tampa, Atlanta, Charlotte, Dallas, Nashville, Phoenix)",
        "notes": "Maior rede de consignação de clássicos dos EUA com estoque próprio inspecionado em 6 estados.",
    },
    {
        "portal_id": "carsandbids",
        "portal_name": "Cars & Bids",
        "category_scope": "Enthusiast Car Auctions",
        "filter_hierarchy": "Busca Unificada (q) > Marca > Modelo > Ano/Era",
        "endpoint_type": "SPA Search API + Hydration",
        "url_template": "https://carsandbids.com/search?q={year}+{make}+{model}+{trim}",
        "param_make": "Query q={make}",
        "param_model": "Query q={model}",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year} ou start_year/end_year",
        "param_price_min": "N/A (leilão)",
        "param_price_max": "N/A (leilão)",
        "param_zip": "Nationwide EUA",
        "notes": "Focado em clássicos modernos, esportivos e colecionáveis; busca via query unificada q=.",
    },
    {
        "portal_id": "mecum",
        "portal_name": "Mecum Auctions",
        "category_scope": "Live & Online Collector Car Auctions (Maior dos EUA)",
        "filter_hierarchy": "Categoria (Cars) > Ano > Marca > Modelo > Versão (q)",
        "endpoint_type": "Lot Search + Next.js Hydration",
        "url_template": "https://www.mecum.com/lots/?configure[filters]=taxonomies.run_type:Cars&q={year}+{make}+{model}+{trim}",
        "param_make": "Query q={make} ou facet make",
        "param_model": "Query q={model} ou facet model",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year} ou year range",
        "param_price_min": "estimate_low (leilão)",
        "param_price_max": "estimate_high (leilão)",
        "param_zip": "Nationwide Auction Venues (Kissimmee FL, Indy, Dallas, Las Vegas, Monterey)",
        "notes": "Maior leiloeira presencial de muscle cars e clássicos dos EUA; taxonomia run_type:Cars descarta Road Art/memorabilia.",
    },
    {
        "portal_id": "barrettjackson",
        "portal_name": "Barrett-Jackson Auctions",
        "category_scope": "No-Reserve Collector Car Auctions",
        "filter_hierarchy": "Evento/Docket > Ano > Marca > Modelo > Versão",
        "endpoint_type": "Docket Search + JSON State",
        "url_template": "https://www.barrett-jackson.com/search?q={year}+{make}+{model}+{trim}",
        "param_make": "Query q={make} ou Make",
        "param_model": "Query q={model} ou Model",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year} ou Year",
        "param_price_min": "N/A (leilão No-Reserve)",
        "param_price_max": "N/A (leilão No-Reserve)",
        "param_zip": "Nationwide (Scottsdale AZ, Palm Beach FL, Las Vegas NV)",
        "notes": "Especialista em leilões sem reserva (No-Reserve) de clássicos americanos e restomods.",
    },
    {
        "portal_id": "rmsothebys",
        "portal_name": "RM Sotheby's",
        "category_scope": "Blue-Chip Classic & Collector Auctions",
        "filter_hierarchy": "Categoria (Cars) > Marca > Modelo > Ano > Versão",
        "endpoint_type": "Search Query + Lot Cards",
        "url_template": "https://rmsothebys.com/en/search?q={year}+{make}+{model}+{trim}&category=Cars",
        "param_make": "Query q={make}",
        "param_model": "Query q={model}",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year}",
        "param_price_min": "estimate_min",
        "param_price_max": "estimate_max",
        "param_zip": "Nationwide (Amelia Island FL, Miami FL, Monterey CA, Arizona)",
        "notes": "Principal casa de leilões de clássicos raros, europeus e americanos de coleção nos EUA.",
    },
    {
        "portal_id": "bonhams",
        "portal_name": "Bonhams Cars",
        "category_scope": "Collector Motorcar Auctions & Online Market",
        "filter_hierarchy": "Departamento (Motor Cars) > Marca > Modelo > Ano",
        "endpoint_type": "Lot Search API + JSON-LD",
        "url_template": "https://cars.bonhams.com/search/?q={year}+{make}+{model}+{trim}",
        "param_make": "Query q={make}",
        "param_model": "Query q={model}",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year}",
        "param_price_min": "low_estimate",
        "param_price_max": "high_estimate",
        "param_zip": "Nationwide EUA (Amelia Island, Quail/Monterey, Scottsdale & Online)",
        "notes": "Reúne leilões presenciais tradicionais e leilões online contínuos (Bonhams Cars Online) nos EUA.",
    },
    {
        "portal_id": "hagerty",
        "portal_name": "Hagerty Marketplace",
        "category_scope": "Hagerty Online Auctions & Broad Arrow",
        "filter_hierarchy": "Tipo (Auctions) > Ano > Marca > Modelo > Versão",
        "endpoint_type": "Next.js Marketplace Search",
        "url_template": "https://www.hagerty.com/marketplace/search?q={year}+{make}+{model}+{trim}&type=auctions",
        "param_make": "Query q={make} ou make={make_slug}",
        "param_model": "Query q={model} ou model={model_slug}",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year} ou yearFrom/yearTo",
        "param_price_min": "priceFrom",
        "param_price_max": "priceTo",
        "param_zip": "Nationwide EUA",
        "notes": "Plataforma oficial de leilões da maior seguradora e avaliadora de carros clássicos dos EUA (Hagerty Valuation).",
    },
    {
        "portal_id": "pcarmarket",
        "portal_name": "PCarMarket Auctions",
        "category_scope": "Porsche, Exotic & Classic Enthusiast Auctions",
        "filter_hierarchy": "Busca de Lotes (q) > Marca > Modelo > Ano",
        "endpoint_type": "Auction Search + HTML/JSON Cards",
        "url_template": "https://www.pcarmarket.com/auction/search/?q={year}+{make}+{model}+{trim}",
        "param_make": "Query q={make}",
        "param_model": "Query q={model}",
        "param_trim": "Query q={trim}",
        "param_year": "Query q={year}",
        "param_price_min": "N/A (lance atual)",
        "param_price_max": "N/A (lance atual)",
        "param_zip": "Nationwide EUA",
        "notes": "Forte referência em leilões online nos EUA para Porsche (356, 911, 912), europeus e muscle cars.",
    },
    {
        "portal_id": "copart",
        "portal_name": "Copart Auto Auctions",
        "category_scope": "Nationwide Auto, Classic & Restoration Auctions",
        "filter_hierarchy": "Query Livre / Categoria Classics > Marca > Modelo > Ano",
        "endpoint_type": "Lot Search Inventory",
        "url_template": "https://www.copart.com/lotSearchResults?free=true&query={year}+{make}+{model}+{trim}",
        "param_make": "query={make} ou /popular/make/{make_slug}",
        "param_model": "query={model}",
        "param_trim": "query={trim}",
        "param_year": "query={year}",
        "param_price_min": "current_bid / buy_it_now",
        "param_price_max": "current_bid / buy_it_now",
        "param_zip": "200+ Pátios Nationwide nos 50 Estados dos EUA",
        "notes": "Maior leilão automotivo dos EUA; excelente para projetos de restauração, barn finds e clássicos Clean Title.",
    },
    {
        "portal_id": "iaai",
        "portal_name": "IAAI Auctions",
        "category_scope": "Insurance & Specialty Vehicle Auctions Nationwide",
        "filter_hierarchy": "Keyword Search > Ano > Marca > Modelo > Versão",
        "endpoint_type": "Inventory Search + Vehicle Details",
        "url_template": "https://www.iaai.com/Search?Keyword={year}+{make}+{model}+{trim}",
        "param_make": "Keyword={make}",
        "param_model": "Keyword={model}",
        "param_trim": "Keyword={trim}",
        "param_year": "Keyword={year}",
        "param_price_min": "current_bid / buy_now",
        "param_price_max": "current_bid / buy_now",
        "param_zip": "Pátios Nationwide em todos os estados dos EUA",
        "notes": "Leilões nacionais de seguradoras e frotas especiais nos EUA, incluindo veículos íntegros (Run & Drive) e clássicos.",
    },
]

ALL_PORTAL_IDS: list[str] = [r["portal_id"] for r in PORTAL_RULES]
AUCTION_PORTAL_IDS: list[str] = [
    "bringatrailer",
    "carsandbids",
    "mecum",
    "barrettjackson",
    "rmsothebys",
    "bonhams",
    "hagerty",
    "pcarmarket",
    "copart",
    "iaai",
]


def find_make(query: str) -> Optional[dict[str, Any]]:
    """Find canonical make by name or slug."""
    q_clean = str(query or "").strip().lower()
    q_slug = normalize_slug(q_clean)
    for m in CANONICAL_MAKES:
        if m["slug"] == q_slug or m["canonical_name"].lower() == q_clean:
            return m
    return None


def find_model(make_dict: dict[str, Any], query: str) -> Optional[dict[str, Any]]:
    """Find canonical model inside a make dict by name, slug, or sub-token."""
    q_clean = str(query or "").strip().lower()
    q_slug = normalize_slug(q_clean)
    for mod in make_dict.get("models", []):
        if mod["slug"] == q_slug or mod["canonical_name"].lower() == q_clean:
            return mod
    # Secondary match for combined labels like "Chevy II / Nova" when user/watchlist has "Nova"
    for mod in make_dict.get("models", []):
        parts = [p.strip().lower() for p in mod["canonical_name"].split("/")]
        if q_clean in parts or any(normalize_slug(p) == q_slug for p in parts):
            return mod
    return None


def resolve_portal_slugs(make_input: str, model_input: str) -> dict[str, dict[str, str]]:
    """
    Resolve canonical or user-provided make/model to exact identifiers accepted by external portals.
    """
    clean_make = make_input.strip()
    clean_model = model_input.strip()
    primary_model_part = clean_model.split("/")[0].strip()

    make_obj = find_make(clean_make)
    make_res: dict[str, str] = {
        "canonical": make_obj["canonical_name"] if make_obj else clean_make,
        "slug": make_obj["slug"] if make_obj else normalize_slug(clean_make),
    }

    model_res: dict[str, str] = {
        "canonical": clean_model,
        "slug": normalize_slug(primary_model_part),
    }

    text_portals = {
        "ebay", "cargurus", "mecum", "barrettjackson", "rmsothebys",
        "bonhams", "pcarmarket", "copart", "iaai",
    }

    if make_obj:
        for p in ALL_PORTAL_IDS:
            make_res[p] = make_obj.get("portal_slugs", {}).get(p, make_obj["slug"])
        model_obj = find_model(make_obj, clean_model)
        if model_obj:
            model_res["canonical"] = model_obj["canonical_name"]
            model_res["slug"] = model_obj["slug"]
            for p in ALL_PORTAL_IDS:
                raw_val = model_obj.get("portal_slugs", {}).get(p, model_obj["slug"])
                if p in text_portals and "/" in raw_val:
                    raw_val = raw_val.split("/")[0].strip()
                model_res[p] = raw_val
        else:
            for p in ALL_PORTAL_IDS:
                model_res[p] = primary_model_part if p in text_portals else normalize_slug(primary_model_part)
    else:
        for p in ALL_PORTAL_IDS:
            make_res[p] = clean_make if p in text_portals else normalize_slug(clean_make)
            model_res[p] = primary_model_part if p in text_portals else normalize_slug(primary_model_part)

    return {"make": make_res, "model": model_res}


def get_available_years(makes: Optional[list[dict[str, Any]]] = None, max_year: Optional[int] = None) -> list[int]:
    """Return sorted descending list of eligible production years (>= 30 years old for Brazil import)."""
    source = makes if makes is not None else CANONICAL_MAKES
    cap = int(max_year) if max_year is not None else get_max_importable_year()
    years: set[int] = set()
    for mk in source:
        for md in mk.get("models", []):
            ymn = int(md.get("year_min_typical") or 0)
            ymx = int(md.get("year_max_typical") or 0)
            if ymn <= 0 or ymx <= 0 or ymn > cap:
                continue
            ymx_capped = min(ymx, cap, 2026)
            if 1900 <= ymn <= ymx_capped:
                years.update(range(ymn, ymx_capped + 1))
    return sorted(years, reverse=True)


def filter_models_by_year(
    models: list[dict[str, Any]],
    year: Optional[int] = None,
    year_min: Optional[int] = None,
    year_max: Optional[int] = None,
    max_import_year: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Return models & generations active in [year_min, year_max] and eligible for Brazil import (>= 30 years)."""
    cap = int(max_import_year) if max_import_year is not None else get_max_importable_year()

    if year is not None:
        q_min = q_max = int(year)
        if q_min > cap:
            return []
    elif year_min is not None or year_max is not None:
        q_min = int(year_min if year_min is not None else 1900)
        q_max = int(year_max if year_max is not None else cap)
        if q_min > q_max:
            q_min, q_max = q_max, q_min
        q_max = min(q_max, cap)
        if q_min > q_max:
            return []
    else:
        q_min, q_max = 1900, cap

    filtered: list[dict[str, Any]] = []
    for md in models:
        ymn = int(md.get("year_min_typical") or 1900)
        ymx = int(md.get("year_max_typical") or cap)
        if ymn > cap or ymx < q_min or ymn > q_max:
            continue
        md_copy = dict(md)
        md_copy["year_max_typical"] = min(ymx, cap)
        gens = md.get("generations") or []
        if gens:
            matching_gens: list[dict[str, Any]] = []
            for g in gens:
                g_min = int(g.get("year_min") or 1900)
                g_max = int(g.get("year_max") or cap)
                if g_min > cap or g_max < q_min or g_min > q_max:
                    continue
                g_copy = dict(g)
                if g_max > cap:
                    g_copy["year_max"] = cap
                    old_lbl = str(g_copy.get("label") or "")
                    if str(g_max) in old_lbl:
                        g_copy["label"] = old_lbl.replace(str(g_max), str(cap))
                matching_gens.append(g_copy)
            if not matching_gens:
                continue
            md_copy["generations"] = matching_gens
        filtered.append(md_copy)
    return filtered


def filter_taxonomy_by_year(
    makes: list[dict[str, Any]],
    year: Optional[int] = None,
    year_min: Optional[int] = None,
    year_max: Optional[int] = None,
    max_import_year: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Filter Make->Model->Generation tree to selected year/range and >= 30-year Brazil import rule."""
    out: list[dict[str, Any]] = []
    for mk in makes:
        matched_models = filter_models_by_year(
            mk.get("models", []),
            year=year,
            year_min=year_min,
            year_max=year_max,
            max_import_year=max_import_year,
        )
        if matched_models:
            mk_copy = dict(mk)
            mk_copy["models"] = matched_models
            out.append(mk_copy)
    return out
