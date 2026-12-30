"""The format every source returns, so that loading works the same for all."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Dataset:
    key_columns: list[str]
    attribute_columns: list[str]  # text columns; "value" is always added as a number
    rows: list[dict]

    @property
    def columns(self) -> list[str]:
        return [*self.key_columns, *self.attribute_columns, "value"]

    def validate(self) -> None:
        """Stop bad responses before they reach the warehouse."""
        if not self.rows:
            raise ValueError("the source returned no rows")
        if all(row["value"] is None for row in self.rows):
            raise ValueError("the source returned only empty values")
        keys = {tuple(row[column] for column in self.key_columns) for row in self.rows}
        if len(keys) != len(self.rows):
            raise ValueError("the source returned duplicate keys")
