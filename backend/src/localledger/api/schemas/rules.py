from pydantic import Field

from localledger.api.schemas.common import ApiModel
from localledger.domain.enums import RuleField, RuleOperator


class ConditionModel(ApiModel):
    """See ``domain.rules``: amounts in cents without sign, ``between`` as "min:max"."""

    field: RuleField
    operator: RuleOperator
    value: str


class RuleIn(ApiModel):
    name: str
    category_id: int
    conditions: list[ConditionModel] = Field(min_length=1)
    priority: int = 100
    active: bool = True
    created_from_transaction_id: int | None = None


class RuleUpdateIn(ApiModel):
    """Only fields that are sent are changed; ``conditions`` replaces all conditions."""

    name: str | None = None
    category_id: int | None = None
    conditions: list[ConditionModel] | None = Field(default=None, min_length=1)
    priority: int | None = None
    active: bool | None = None


class RuleOut(ApiModel):
    id: int
    name: str
    category_id: int
    priority: int
    active: bool
    created_from_transaction_id: int | None
    conditions: list[ConditionModel]


class RuleTestIn(RuleIn):
    #: Set when testing changes to an existing rule.
    rule_id: int | None = None


class RuleTestOut(ApiModel):
    matching_count: int
    would_change_count: int
    sample_transaction_ids: list[int]


class PreviousCategoryModel(ApiModel):
    """Automatic category of a transaction before a new rule took it over."""

    transaction_id: int
    category_id: int | None
    rule_id: int | None


class AppliedRuleOut(ApiModel):
    rule: RuleOut
    #: One entry per transaction the rule took over; send it back to undo the rule.
    previous: list[PreviousCategoryModel]


class RevertRuleIn(ApiModel):
    previous: list[PreviousCategoryModel]


class RuleSuggestionOut(ApiModel):
    name: str
    category_id: int
    conditions: list[ConditionModel]
    priority: int
    active: bool
    created_from_transaction_id: int | None


class ReorderIn(ApiModel):
    rule_ids: list[int] = Field(min_length=1)
