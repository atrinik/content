"""One-time conversion of the Classic maps to a Tilewright world.

See docs/WORLD_CONVERSION.md. The package is removed after the switch.
"""


class ConversionError(ValueError):
    """The authored content has something the converter does not know."""
