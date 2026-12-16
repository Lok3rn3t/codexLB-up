from __future__ import annotations

from dataclasses import dataclass, field, replace

from app.db.models import Account, AdditionalUsageHistory, UsageHistory
from app.modules.quota_planner.logic import PlannerSettings
from app.modules.usage.reserves import ReserveBlock, reserve_failure


@dataclass(frozen=True, slots=True)
class SelectionInputs:
    accounts: list[Account]
    latest_primary: dict[str, UsageHistory | AdditionalUsageHistory]
    latest_secondary: dict[str, UsageHistory | AdditionalUsageHistory]
    latest_monthly: dict[str, UsageHistory]
    # Resolve ownership before transient routing filters; keep that stronger
    # candidate pool alongside the effective routing pool.
    continuity_owner_candidates: list[Account] | None = None
    # Sticky mutation authority precedes model/service-tier eligibility; keep
    # it separate because a model-ineligible account can still own the raw row
    # this authenticated request may retire.
    sticky_mutation_authority_account_ids: frozenset[str] | None = None
    quota_planner_settings: PlannerSettings = PlannerSettings()
    runtime_accounts: list[Account] | None = None
    error_message: str | None = None
    error_code: str | None = None
    ignore_standard_quota_account_ids: frozenset[str] = frozenset()
    ignore_standard_quota_status: bool = False
    persist_standard_quota_status: bool = True
    routing_policy_override: str | None = None
    quota_admitted_catalog_omission_account_ids: frozenset[str] = frozenset()
    # C2-3 resilience toggles: resolved once per selection from the dashboard
    # snapshot passed to ``select_account``; None = inherit the env alias.
    soft_drain_enabled: bool | None = None
    reserve_blocks: dict[str, ReserveBlock] = field(default_factory=dict)

    def without_reserved_accounts(self, required_account_id: str | None = None) -> SelectionInputs:
        """Filter after authorization and exclusions, preserving pre-filter ownership evidence."""
        if not self.reserve_blocks or not self.accounts:
            return self
        remaining = [a for a in self.accounts if a.id not in self.reserve_blocks]
        if len(remaining) == len(self.accounts):
            return self
        filtered = replace(
            self,
            accounts=remaining,
            continuity_owner_candidates=self.effective_continuity_owner_candidates,
            sticky_mutation_authority_account_ids=self.effective_sticky_mutation_authority_account_ids,
        )
        if required_account_id is not None:
            if not any(a.id == required_account_id for a in self.accounts):
                return filtered
            block = self.reserve_blocks.get(required_account_id)
        elif remaining:
            return filtered
        else:
            # If one window is unknown, fresh data could restore capacity.
            blocks = [self.reserve_blocks[a.id] for a in self.accounts]
            block = next((b for b in blocks if b.endswith("_unavailable")), blocks[0])
        if block is None:
            return filtered
        code, message = reserve_failure(block)
        return replace(filtered, accounts=[], error_message=message, error_code=code)

    @property
    def effective_continuity_owner_candidates(self) -> list[Account]:
        if self.continuity_owner_candidates is None:
            return self.accounts
        return self.continuity_owner_candidates

    @property
    def effective_sticky_mutation_authority_account_ids(self) -> frozenset[str]:
        if self.sticky_mutation_authority_account_ids is None:
            return frozenset(account.id for account in self.effective_continuity_owner_candidates)
        return self.sticky_mutation_authority_account_ids
