from dataclasses import dataclass

DEV_REPO = "birdsql/bird_sql_dev_20251106"
DEV_REVISION = "3c11fb193e5439b338e23677fa0aae11e8b85db9"
MINIDEV_REPO = "birdsql/bird_mini_dev"
MINIDEV_REVISION = "5b256b5a9c17478f06ed6912612e9a14d17065c8"
TRAIN_ZIP = "https://bird-bench.oss-cn-beijing.aliyuncs.com/train.zip"
HARBOR_REPO = "3036197201/bird-mini-dev-sqlite"
KNOWN_DATABASES = ("card_games", "formula_1", "thrombosis_prediction")
DATABASES = (
    "california_schools",
    "card_games",
    "codebase_community",
    "debit_card_specializing",
    "european_football_2",
    "financial",
    "formula_1",
    "student_club",
    "superhero",
    "thrombosis_prediction",
    "toxicology",
)
TIME_LIMIT_SECONDS = 30.0
SQLITE_VERSION = "3.55.0"
REFERENCE_RUNS = (
    ("dev-20251106", "dev-zip-2024", "minidev-zip-2024"),
    ("minidev-2026", "minidev-2026", "minidev-zip-2024"),
)


@dataclass(frozen=True)
class File:
    name: str
    url: str
    sha256: str
    size: int


@dataclass(frozen=True)
class ZipMember:
    name: str
    archive: str
    archive_size: int
    member: str
    crc32: str
    sha256: str
    size: int


@dataclass(frozen=True)
class Package:
    name: str
    url: str
    size: int
    sha256: str
    inner: str
    prefix: str
    databases: dict[str, str | None]


@dataclass(frozen=True)
class Seed:
    database: str
    tag: str
    layer: str
    sha256: str | None


def hub(repo: str, revision: str, path: str) -> str:
    return f"https://huggingface.co/datasets/{repo}/resolve/{revision}/{path}"


DEV = File(
    "dev_20251106.json",
    hub(DEV_REPO, DEV_REVISION, "data/dev_20251106-00000-of-00001.json"),
    "ffd8018378ddb1a8794753e0a31cfc81862ff7318a5184c22f3dc4ce03a03feb",
    946793,
)
MINIDEV = File(
    "mini_dev_sqlite_2026.jsonl",
    hub(MINIDEV_REPO, MINIDEV_REVISION, "data/mini_dev_sqlite.jsonl"),
    "926af2a0d1b47e5d0d15a7aa8a34d4721007f4550a881555b6a89496b54a2606",
    471159,
)
SCHEMAS = File(
    "schemas_sqlite.json",
    hub(MINIDEV_REPO, MINIDEV_REVISION, "baseline_inference/schemas/sqlite.json"),
    "5176e324a72e80a8a37a12285596d123e0ba6c310dceaa9f13a1e413ee88ff5b",
    77936,
)
TEMPLATE = File(
    "prompt_template.txt",
    hub(MINIDEV_REPO, MINIDEV_REVISION, "baseline_inference/prompt_template.txt"),
    "62b75a140957583fb04f9cfa8962f704332f3e3cb437ddd2784783e9ee7b176a",
    1071,
)
BASELINE_PROMPTS = File(
    "baseline_mini_dev_sqlite.jsonl",
    hub(MINIDEV_REPO, MINIDEV_REVISION, "baseline_inference/mini_dev_sqlite.jsonl"),
    "b060ee9cb69be62a052f5e40367afeb2cf08f345f15ca318fd9a0f9bf52d53ef",
    4929463,
)
MINIDEV_2025 = File(
    "mini_dev_sqlite_2025.json",
    hub(
        MINIDEV_REPO,
        MINIDEV_REVISION,
        "archive/bird_mini_dev_2025-07-04/data/mini_dev_sqlite-00000-of-00001.json",
    ),
    "88ceb0710163cae46a256ecea8f0a8c98286599530b60587fda5c3cfe57d45d2",
    278513,
)
TRAIN = ZipMember(
    "train.json",
    TRAIN_ZIP,
    8919543554,
    "train/train.json",
    "e3b16a33",
    "abf17d3def22f56f41b3e139b94bba3fa4a986280abcbf6df2d7f30150695520",
    4321661,
)
FILES = (DEV, MINIDEV, SCHEMAS, TEMPLATE, BASELINE_PROMPTS, MINIDEV_2025)

DEV_ZIP = Package(
    "dev-zip-2024",
    "https://bird-bench.oss-cn-beijing.aliyuncs.com/dev.zip",
    346207293,
    "cdd6d19faeb45a23970b98d3ef6c40a87987c95459c2cf12076897a60cf5a630",
    "dev_20240627/dev_databases.zip",
    "dev_databases/",
    {
        "california_schools": "986817d793479801ed55133e55aa27e335422c0cd3866b54a3d6317b7c5f09c1",
        "card_games": "c98bdb57fe7474da798b407785544b9af0daaad5d61fd21e2a73309493bc1227",
        "codebase_community": "92101be6d2a9f6adceea59d38f6d1c556087f9eea1432432a21268cb1348036d",
        "debit_card_specializing": "b3d149ad05746dbbe5116e229e17e18f09c39db43cf117d9ef3441753608b691",
        "european_football_2": "e4d361dbeec6591a4b315877c0c481da05c8ff5a3d389b34d6e17b6f15bee4e0",
        "financial": "d15d89cdb068a202b6f2b99342af44dffc1d52545b39ceaf62efdc0ba570101e",
        "formula_1": "17185981cd747f6cdc374cb02a6096db3130e6ec2ddc582fe1686a28fb4c4c8a",
        "student_club": "eb89bcfe97eefa386a27904ec5aa15159811a7eac894ec659a36e48fa9f76b77",
        "superhero": "75e94a2c3236ee3bb2c01fb97a1c4b4c1c269bcefd4eab1d04be323d2d0825b1",
        "thrombosis_prediction": "e7e16d74b4731b4b8d33fdbe8c29cd5622620788ce8d1f335631f65fc7cf1db9",
        "toxicology": "f5fa7f21af1ad878ff8fef1b0582b8cb2d7ed63dbac65ff16d2ba05667650c5b",
    },
)
MINIDEV_ZIP = Package(
    "minidev-zip-2024",
    "https://bird-bench.oss-cn-beijing.aliyuncs.com/minidev.zip",
    800943648,
    "cc48ba16838204e4e214512030cb572eeb5f7bcdd999bae4b9b6ff12ec13b92f",
    "",
    "minidev/MINIDEV/dev_databases/",
    {
        "california_schools": "c0903eec662e63068fd1d14403d3d6c1d473287fc10c4356333ea58f878db983",
        "card_games": "c98bdb57fe7474da798b407785544b9af0daaad5d61fd21e2a73309493bc1227",
        "codebase_community": "92101be6d2a9f6adceea59d38f6d1c556087f9eea1432432a21268cb1348036d",
        "debit_card_specializing": "b3d149ad05746dbbe5116e229e17e18f09c39db43cf117d9ef3441753608b691",
        "european_football_2": "f72f5c9b990371417288a67b27a02e601ef904d45525c2c9f7931fb01001c536",
        "financial": "d15d89cdb068a202b6f2b99342af44dffc1d52545b39ceaf62efdc0ba570101e",
        "formula_1": "79770caf966707e35516fa566e24b40ae515c74ec1ec4631235245645b87b24d",
        "student_club": "eb89bcfe97eefa386a27904ec5aa15159811a7eac894ec659a36e48fa9f76b77",
        "superhero": "75e94a2c3236ee3bb2c01fb97a1c4b4c1c269bcefd4eab1d04be323d2d0825b1",
        "thrombosis_prediction": "87583183c3dc472fba04de702965560a9d7c0a548836613f242317e0eeb83f00",
        "toxicology": "35ef27ae6bdfda530e125ed369666ac0abb8bc8c0bcc0ad09407f547ecb61a93",
    },
)
PACKAGES = (DEV_ZIP, MINIDEV_ZIP)

SEEDS = (
    Seed(
        "california_schools",
        "harbor-minidev1024-r1-california_schools-c0903eec662e-1e876b3a",
        "sha256:8569ccfa46196208519bde00dc8b6e560678a03dc8eee9df99fcded4a3783c2b",
        "c0903eec662e63068fd1d14403d3d6c1d473287fc10c4356333ea58f878db983",
    ),
    Seed(
        "card_games",
        "harbor-minidev1024-r1-card_games-c98bdb57fe74-1e876b3a",
        "sha256:0276b4212ff242b539f9e53b397fdf5fd5d2e6d9c856aeb8b5ae608d51ba8824",
        "c98bdb57fe7474da798b407785544b9af0daaad5d61fd21e2a73309493bc1227",
    ),
    Seed(
        "codebase_community",
        "harbor-minidev1024-r1-codebase_community-92101be6d2a9-1e876b3a",
        "sha256:930386ab044a4b31e0056fb989891671e3cb7e91b12a155a0d94962966ce90db",
        "92101be6d2a9f6adceea59d38f6d1c556087f9eea1432432a21268cb1348036d",
    ),
    Seed(
        "debit_card_specializing",
        "harbor-minidev1024-r1-debit_card_specializing-b3d149ad0574-1e876b3a",
        "sha256:5f5105b18d68ca94d8343f0149a1913c401edecdbf2bcc5794306321867ef83a",
        "b3d149ad05746dbbe5116e229e17e18f09c39db43cf117d9ef3441753608b691",
    ),
    Seed(
        "european_football_2",
        "harbor-minidev1024-r1-european_football_2-f72f5c9b9903-1e876b3a",
        "sha256:abd13f5508b88e42767d43aa1b48c3dd6fba5cabcea94b317253ed553c5ab1c6",
        "f72f5c9b990371417288a67b27a02e601ef904d45525c2c9f7931fb01001c536",
    ),
    Seed(
        "financial",
        "harbor-minidev1024-r1-financial-d15d89cdb068-1e876b3a",
        "sha256:da9a4cc478ae9e557ebe09c87bc5de73a6285efc73d5a74216fcda49c9e0ee71",
        "d15d89cdb068a202b6f2b99342af44dffc1d52545b39ceaf62efdc0ba570101e",
    ),
    Seed(
        "formula_1",
        "harbor-minidev1024-r1-formula_1-79770caf9667-1e876b3a",
        "sha256:66b2ceb89e1944cae67540af2037956596f34eaf1a206a76b03362035bc586ef",
        "79770caf966707e35516fa566e24b40ae515c74ec1ec4631235245645b87b24d",
    ),
    Seed(
        "student_club",
        "harbor-minidev1024-r1-student_club-eb89bcfe97ee-1e876b3a",
        "sha256:0a3b5bbc328122c9a8df23b0aa60ee262d6bc23a1ac10d787ff5484f267f172d",
        "eb89bcfe97eefa386a27904ec5aa15159811a7eac894ec659a36e48fa9f76b77",
    ),
    Seed(
        "superhero",
        "harbor-minidev1024-r1-superhero-75e94a2c3236-1e876b3a",
        "sha256:f08a59d7fa72ee0f719adc00fc1cc3cb6c721699b29146b05a00472c9e516488",
        "75e94a2c3236ee3bb2c01fb97a1c4b4c1c269bcefd4eab1d04be323d2d0825b1",
    ),
    Seed(
        "thrombosis_prediction",
        "harbor-minidev1024-r1-thrombosis_prediction-87583183c3dc-1e876b3a",
        "sha256:908b4bb0961baf42e0508b62a70e4301d60ec51952ad7c25b04777bc29bb29a6",
        "87583183c3dc472fba04de702965560a9d7c0a548836613f242317e0eeb83f00",
    ),
    Seed(
        "toxicology",
        "harbor-minidev1024-r1-toxicology-4df4094208e0-1e876b3a",
        "sha256:4e7958410b66a21959c5e5ec13abf303bc2693a769c30d94cff6064a28b59ca3",
        "4df4094208e0799d5e5f0e2b5bc5c415cf87b1208ebaf8f4c14c7af445b682c5",
    ),
)
