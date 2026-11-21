"""Text/number limits shared by every entry point that writes the same column.

Keeping one definition prevents a value that one flow accepts from failing
(or being truncated) in another. Values mirror the model/database columns.
"""

ASSET_TAG_MAX = 80          # ITAssetMixin.asset_tag  String(80)
SERIAL_NUMBER_MAX = 120     # ITAssetMixin.serial_number  String(120)
MANUFACTURER_MAX = 120      # ITAssetMixin.manufacturer  String(120)
MODEL_MAX = 120             # ITAssetMixin.model  String(120)
BATCH_MAX = 120
POWER_SUPPLY_MODEL_MAX = 65536  # TEXT column, bounded like the other free text
DATABASE_INTEGER_MAX = 2147483647  # PostgreSQL INTEGER; identities above it never exist
POWER_SUPPLY_WATTS_MAX = DATABASE_INTEGER_MAX  # INTEGER column
# monitor.polegadas NUMERIC(5, 2): at most 3 integer digits and 2 decimals.
SCREEN_SIZE_MAX = 999.99
