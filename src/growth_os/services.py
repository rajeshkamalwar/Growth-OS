from collections.abc import Mapping
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy.exc import IntegrityError

from growth_os.api.errors import ConflictError, NotFoundError
from growth_os.api.schemas import (
    AutonomyPolicyResponse,
    BusinessContextResponse,
    BusinessProfileResponse,
    OnboardingStatusResponse,
    OnboardingStep,
    PrimaryGrowthGoalResponse,
    SiteResponse,
    WorkspaceCompetitorResponse,
    WorkspaceResponse,
)
from growth_os.db.models import (
    AuditEvent,
    Connector,
    Membership,
    Site,
    Tenant,
    Workspace,
    WorkspaceAutonomyPolicy,
    WorkspaceBusinessProfile,
    WorkspaceCompetitor,
    WorkspacePrimaryGrowthGoal,
)
from growth_os.repositories import FoundationRepository, TenantContext

Entity = TypeVar("Entity", Tenant, Workspace, Membership, Site, Connector)
OwnedEntity = TypeVar("OwnedEntity", Workspace, Membership, Site, Connector)


class FoundationService:
    def __init__(self, repository: FoundationRepository) -> None:
        self.repository = repository

    async def create_tenant(self, *, name: str) -> Tenant:
        tenant = Tenant(name=name)
        return await self._persist_with_audit(
            tenant,
            self._foundation_audit(tenant, "tenant.created", "tenant", ["name"]),
        )

    async def get_business_context(
        self, context: TenantContext, workspace_id: UUID
    ) -> BusinessContextResponse:
        workspace = await self.get_owned(Workspace, context, workspace_id)
        sites, sites_total = await self.repository.list_workspace_sites(
            context, workspace_id, limit=100
        )
        profile = await self.repository.get_business_profile(context, workspace_id)
        goal = await self.repository.get_primary_growth_goal(context, workspace_id)
        competitors, competitors_total = await self.repository.list_competitors(
            context, workspace_id, limit=100, offset=0
        )
        policy = await self.repository.get_autonomy_policy(context, workspace_id)
        onboarding_status = await self.get_onboarding_status(context, workspace_id)
        return BusinessContextResponse(
            tenant_id=context.tenant_id,
            workspace=WorkspaceResponse.model_validate(workspace),
            sites=[SiteResponse.model_validate(site) for site in sites],
            sites_total=sites_total,
            business_profile=(
                BusinessProfileResponse.model_validate(profile) if profile is not None else None
            ),
            primary_goal=(
                PrimaryGrowthGoalResponse.model_validate(goal) if goal is not None else None
            ),
            competitors=[WorkspaceCompetitorResponse.model_validate(item) for item in competitors],
            competitors_total=competitors_total,
            is_context_truncated=(sites_total > len(sites) or competitors_total > len(competitors)),
            autonomy_preference=(
                AutonomyPolicyResponse.model_validate(policy) if policy is not None else None
            ),
            onboarding_status=onboarding_status,
        )

    async def get_onboarding_status(
        self, context: TenantContext, workspace_id: UUID
    ) -> OnboardingStatusResponse:
        await self.get_owned(Workspace, context, workspace_id)
        status = await self.repository.get_onboarding_record_status(context, workspace_id)
        ordered_steps = (
            (OnboardingStep.SITE, status.has_site),
            (OnboardingStep.BUSINESS_PROFILE, status.has_business_profile),
            (OnboardingStep.PRIMARY_GROWTH_GOAL, status.has_primary_growth_goal),
            (OnboardingStep.AUTONOMY_POLICY, status.has_autonomy_policy),
        )
        flags = tuple(present for _, present in ordered_steps)
        return OnboardingStatusResponse(
            tenant_id=context.tenant_id,
            workspace_id=workspace_id,
            has_site=status.has_site,
            has_business_profile=status.has_business_profile,
            has_primary_growth_goal=status.has_primary_growth_goal,
            has_autonomy_policy=status.has_autonomy_policy,
            is_foundation_complete=all(flags),
            missing_steps=[step for step, present in ordered_steps if not present],
        )

    async def get_tenant(self, context: TenantContext) -> Tenant:
        tenant = await self.repository.get_tenant(context)
        if tenant is None:
            raise NotFoundError
        return tenant

    async def update_tenant(self, context: TenantContext, *, name: str) -> Tenant:
        tenant = await self.get_tenant(context)
        tenant.name = name
        return await self._persist_with_audit(
            tenant,
            self._foundation_audit(tenant, "tenant.updated", "tenant", ["name"]),
        )

    async def create_workspace(self, context: TenantContext, *, name: str) -> Workspace:
        await self.get_tenant(context)
        workspace = Workspace(tenant_id=context.tenant_id, name=name)
        return await self._persist_with_audit(
            workspace,
            self._foundation_audit(
                workspace, "workspace.created", "workspace", ["name"], workspace.id
            ),
        )

    async def create_membership(
        self, context: TenantContext, *, workspace_id: UUID, user_id: UUID, role: Any
    ) -> Membership:
        await self.get_owned(Workspace, context, workspace_id)
        return await self._persist(
            Membership(
                tenant_id=context.tenant_id,
                workspace_id=workspace_id,
                user_id=user_id,
                role=role,
            )
        )

    async def create_site(
        self, context: TenantContext, *, workspace_id: UUID, name: str, url: str
    ) -> Site:
        await self.get_owned(Workspace, context, workspace_id)
        site = Site(
            tenant_id=context.tenant_id,
            workspace_id=workspace_id,
            name=name,
            url=url,
        )
        return await self._persist_with_audit(
            site,
            self._foundation_audit(site, "site.created", "site", ["name", "url"], workspace_id),
        )

    async def create_connector(
        self,
        context: TenantContext,
        *,
        workspace_id: UUID,
        site_id: UUID,
        kind: str,
    ) -> Connector:
        site = await self.get_owned(Site, context, site_id)
        if site.workspace_id != workspace_id:
            raise NotFoundError
        return await self._persist(
            Connector(
                tenant_id=context.tenant_id,
                workspace_id=workspace_id,
                site_id=site_id,
                kind=kind,
            )
        )

    async def get_owned(
        self, model: type[OwnedEntity], context: TenantContext, resource_id: UUID
    ) -> OwnedEntity:
        entity = await self.repository.get_owned(model, context, resource_id)
        if entity is None:
            raise NotFoundError
        return entity

    async def list_owned(
        self,
        model: type[OwnedEntity],
        context: TenantContext,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[OwnedEntity], int]:
        await self.get_tenant(context)
        return await self.repository.list_owned(model, context, limit=limit, offset=offset)

    async def update_owned(
        self,
        model: type[OwnedEntity],
        context: TenantContext,
        resource_id: UUID,
        changes: Mapping[str, Any],
    ) -> OwnedEntity:
        entity = await self.get_owned(model, context, resource_id)
        for field, value in changes.items():
            setattr(entity, field, value)
        if isinstance(entity, (Workspace, Site)):
            workspace_id = entity.id if isinstance(entity, Workspace) else entity.workspace_id
            resource_type = "workspace" if isinstance(entity, Workspace) else "site"
            return await self._persist_with_audit(
                entity,
                self._foundation_audit(
                    entity,
                    f"{resource_type}.updated",
                    resource_type,
                    sorted(changes),
                    workspace_id,
                ),
            )
        return await self._persist(entity)

    @staticmethod
    def _foundation_audit(
        entity: Tenant | Workspace | Site,
        event_type: str,
        resource_type: str,
        changed_fields: list[str],
        workspace_id: UUID | None = None,
    ) -> AuditEvent:
        details: dict[str, object] = {"changed_fields": changed_fields}
        if workspace_id is not None:
            details["workspace_id"] = str(workspace_id)
        tenant_id = entity.id if isinstance(entity, Tenant) else entity.tenant_id
        return AuditEvent(
            tenant_id=tenant_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=entity.id,
            actor_id=None,
            details=details,
        )

    async def _persist_with_audit(self, entity: Entity, audit: AuditEvent) -> Entity:
        self.repository.add(entity)
        try:
            await self.repository.flush()
            self.repository.add(audit)
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        except Exception:
            await self.repository.rollback()
            raise
        await self.repository.refresh(entity)
        return entity

    async def create_business_profile(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        values: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspaceBusinessProfile:
        await self.get_owned(Workspace, context, workspace_id)
        profile = WorkspaceBusinessProfile(
            tenant_id=context.tenant_id, workspace_id=workspace_id, **values
        )
        audit = self._profile_audit(
            profile,
            "workspace_business_profile.created",
            sorted(values),
            actor_id,
        )
        self.repository.add(profile)
        self.repository.add(audit)
        return await self._persist_profile(profile)

    async def get_business_profile(
        self, context: TenantContext, workspace_id: UUID
    ) -> WorkspaceBusinessProfile:
        await self.get_owned(Workspace, context, workspace_id)
        profile = await self.repository.get_business_profile(context, workspace_id)
        if profile is None:
            raise NotFoundError
        return profile

    async def update_business_profile(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        changes: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspaceBusinessProfile:
        profile = await self.get_business_profile(context, workspace_id)
        for field, value in changes.items():
            setattr(profile, field, value)
        self.repository.add(
            self._profile_audit(
                profile,
                "workspace_business_profile.updated",
                sorted(changes),
                actor_id,
            )
        )
        return await self._persist_profile(profile)

    async def create_primary_growth_goal(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        values: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspacePrimaryGrowthGoal:
        await self.get_owned(Workspace, context, workspace_id)
        goal = WorkspacePrimaryGrowthGoal(
            tenant_id=context.tenant_id, workspace_id=workspace_id, **values
        )
        self.repository.add(goal)
        self.repository.add(
            self._goal_audit(
                goal, "workspace_primary_growth_goal.created", sorted(values), actor_id
            )
        )
        return await self._persist_goal(goal)

    async def get_primary_growth_goal(
        self, context: TenantContext, workspace_id: UUID
    ) -> WorkspacePrimaryGrowthGoal:
        await self.get_owned(Workspace, context, workspace_id)
        goal = await self.repository.get_primary_growth_goal(context, workspace_id)
        if goal is None:
            raise NotFoundError
        return goal

    async def update_primary_growth_goal(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        changes: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspacePrimaryGrowthGoal:
        goal = await self.get_primary_growth_goal(context, workspace_id)
        for field, value in changes.items():
            setattr(goal, field, value)
        self.repository.add(
            self._goal_audit(
                goal, "workspace_primary_growth_goal.updated", sorted(changes), actor_id
            )
        )
        return await self._persist_goal(goal)

    async def create_autonomy_policy(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        values: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspaceAutonomyPolicy:
        await self.get_owned(Workspace, context, workspace_id)
        policy = WorkspaceAutonomyPolicy(
            tenant_id=context.tenant_id, workspace_id=workspace_id, **values
        )
        self.repository.add(policy)
        self.repository.add(
            self._autonomy_policy_audit(
                policy, "workspace_autonomy_policy.created", sorted(values), actor_id
            )
        )
        return await self._persist_autonomy_policy(policy)

    async def get_autonomy_policy(
        self, context: TenantContext, workspace_id: UUID
    ) -> WorkspaceAutonomyPolicy:
        await self.get_owned(Workspace, context, workspace_id)
        policy = await self.repository.get_autonomy_policy(context, workspace_id)
        if policy is None:
            raise NotFoundError
        return policy

    async def update_autonomy_policy(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        changes: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspaceAutonomyPolicy:
        policy = await self.get_autonomy_policy(context, workspace_id)
        for field, value in changes.items():
            setattr(policy, field, value)
        self.repository.add(
            self._autonomy_policy_audit(
                policy, "workspace_autonomy_policy.updated", sorted(changes), actor_id
            )
        )
        return await self._persist_autonomy_policy(policy)

    async def create_competitor(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        values: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspaceCompetitor:
        await self.get_owned(Workspace, context, workspace_id)
        competitor = WorkspaceCompetitor(
            tenant_id=context.tenant_id, workspace_id=workspace_id, **values
        )
        try:
            self.repository.add(competitor)
            await self.repository.flush()
            self.repository.add(
                self._competitor_audit(
                    competitor, "workspace_competitor.created", sorted(values), actor_id
                )
            )
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        except Exception:
            await self.repository.rollback()
            raise
        await self.repository.refresh(competitor)
        return competitor

    async def list_competitors(
        self,
        context: TenantContext,
        workspace_id: UUID,
        *,
        limit: int,
        offset: int,
        include_archived: bool = False,
    ) -> tuple[list[WorkspaceCompetitor], int]:
        await self.get_owned(Workspace, context, workspace_id)
        return await self.repository.list_competitors(
            context,
            workspace_id,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
        )

    async def get_competitor(
        self, context: TenantContext, workspace_id: UUID, competitor_id: UUID
    ) -> WorkspaceCompetitor:
        await self.get_owned(Workspace, context, workspace_id)
        competitor = await self.repository.get_competitor(context, workspace_id, competitor_id)
        if competitor is None:
            raise NotFoundError
        return competitor

    async def update_competitor(
        self,
        context: TenantContext,
        workspace_id: UUID,
        competitor_id: UUID,
        *,
        changes: Mapping[str, Any],
        actor_id: UUID | None,
    ) -> WorkspaceCompetitor:
        competitor = await self.get_competitor(context, workspace_id, competitor_id)
        for field, value in changes.items():
            setattr(competitor, field, value)
        event_type = "workspace_competitor.updated"
        if set(changes) == {"is_archived"}:
            event_type = (
                "workspace_competitor.archived"
                if changes["is_archived"]
                else "workspace_competitor.restored"
            )
        self.repository.add(
            self._competitor_audit(competitor, event_type, sorted(changes), actor_id)
        )
        return await self._persist_competitor(competitor)

    @staticmethod
    def _competitor_audit(
        competitor: WorkspaceCompetitor,
        event_type: str,
        changed_fields: list[str],
        actor_id: UUID | None,
    ) -> AuditEvent:
        return AuditEvent(
            tenant_id=competitor.tenant_id,
            event_type=event_type,
            resource_type="workspace_competitor",
            resource_id=competitor.id,
            actor_id=actor_id,
            details={
                "workspace_id": str(competitor.workspace_id),
                "changed_fields": changed_fields,
            },
        )

    async def _persist_competitor(self, competitor: WorkspaceCompetitor) -> WorkspaceCompetitor:
        try:
            await self.repository.flush()
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        except Exception:
            await self.repository.rollback()
            raise
        await self.repository.refresh(competitor)
        return competitor

    @staticmethod
    def _autonomy_policy_audit(
        policy: WorkspaceAutonomyPolicy,
        event_type: str,
        changed_fields: list[str],
        actor_id: UUID | None,
    ) -> AuditEvent:
        return AuditEvent(
            tenant_id=policy.tenant_id,
            event_type=event_type,
            resource_type="workspace_autonomy_policy",
            resource_id=policy.id,
            actor_id=actor_id,
            details={
                "workspace_id": str(policy.workspace_id),
                "changed_fields": changed_fields,
            },
        )

    async def _persist_autonomy_policy(
        self, policy: WorkspaceAutonomyPolicy
    ) -> WorkspaceAutonomyPolicy:
        try:
            await self.repository.flush()
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        except Exception:
            await self.repository.rollback()
            raise
        await self.repository.refresh(policy)
        return policy

    @staticmethod
    def _goal_audit(
        goal: WorkspacePrimaryGrowthGoal,
        event_type: str,
        changed_fields: list[str],
        actor_id: UUID | None,
    ) -> AuditEvent:
        return AuditEvent(
            tenant_id=goal.tenant_id,
            event_type=event_type,
            resource_type="workspace_primary_growth_goal",
            resource_id=goal.id,
            actor_id=actor_id,
            details={"workspace_id": str(goal.workspace_id), "changed_fields": changed_fields},
        )

    async def _persist_goal(self, goal: WorkspacePrimaryGrowthGoal) -> WorkspacePrimaryGrowthGoal:
        try:
            await self.repository.flush()
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        except Exception:
            await self.repository.rollback()
            raise
        await self.repository.refresh(goal)
        return goal

    @staticmethod
    def _profile_audit(
        profile: WorkspaceBusinessProfile,
        event_type: str,
        changed_fields: list[str],
        actor_id: UUID | None,
    ) -> AuditEvent:
        return AuditEvent(
            tenant_id=profile.tenant_id,
            event_type=event_type,
            resource_type="workspace_business_profile",
            resource_id=profile.id,
            actor_id=actor_id,
            details={
                "workspace_id": str(profile.workspace_id),
                "changed_fields": changed_fields,
            },
        )

    async def _persist_profile(self, profile: WorkspaceBusinessProfile) -> WorkspaceBusinessProfile:
        try:
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        except Exception:
            await self.repository.rollback()
            raise
        await self.repository.refresh(profile)
        return profile

    async def _persist(self, entity: Entity) -> Entity:
        self.repository.add(entity)
        try:
            await self.repository.commit()
        except IntegrityError as error:
            await self.repository.rollback()
            raise ConflictError from error
        await self.repository.refresh(entity)
        return entity
