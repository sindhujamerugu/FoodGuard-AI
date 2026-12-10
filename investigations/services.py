"""
FoodGuard AI — Investigation Service & Traceability Engine.
"""

from datetime import timedelta
from typing import Any

from django.db import transaction
from django.db.models import Prefetch

from complaints.models import Complaint, ComplaintResponse
from escalation.models import Escalation
from food_reports.models import FoodReport
from food_safety_officers.models import EscalationEvent, OfficerComplaintAssignment
from investigations.models import InvestigationAuditEvent, InvestigationReview


class InvestigationError(Exception):
    """Raised on invalid investigation workflow operations."""


def _serialize_actor_summary(user, role_snapshot: str = "") -> dict[str, Any] | None:
    if user is None:
        return None
    role = role_snapshot or getattr(user, "role", "")
    return {
        "id": user.pk,
        "full_name": user.full_name or user.email,
        "role": role,
    }


def _safe_media_url(report: FoodReport, request=None) -> str | None:
    if not report.image:
        return None
    try:
        url = report.image.url
    except ValueError:
        return None
    if request is not None:
        return request.build_absolute_uri(url)
    return url


class InvestigationAuditService:
    """Writes application-level append-only audit events inside active transactions."""

    @staticmethod
    def record_event(
        *,
        event_type: str,
        summary: str,
        food_report: FoodReport | None = None,
        complaint: Complaint | None = None,
        actor=None,
        actor_role: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> InvestigationAuditEvent:
        resolved_report = food_report
        if resolved_report is None and complaint is not None and complaint.food_report_id:
            resolved_report = complaint.food_report

        resolved_role = actor_role
        if resolved_role is None:
            resolved_role = getattr(actor, "role", "") if actor is not None else "SYSTEM"

        return InvestigationAuditEvent.objects.create(
            food_report=resolved_report,
            complaint=complaint,
            actor=actor,
            actor_role=resolved_role,
            event_type=event_type,
            summary=summary[:255],
            metadata=metadata or {},
        )


class InvestigationService:
    """Orchestrates consolidated read views and independent human review recording."""

    @staticmethod
    def _prefetched_report_queryset():
        return (
            FoodReport.objects.select_related("customer", "restaurant", "ai_analysis")
            .prefetch_related(
                Prefetch(
                    "investigation_reviews",
                    queryset=InvestigationReview.objects.select_related("reviewer").order_by("created_at"),
                ),
                Prefetch(
                    "audit_events",
                    queryset=InvestigationAuditEvent.objects.select_related("actor").order_by("created_at"),
                ),
                Prefetch(
                    "complaints",
                    queryset=Complaint.objects.select_related("customer", "resolved_by", "restaurant")
                    .prefetch_related(
                        Prefetch(
                            "owner_responses",
                            queryset=ComplaintResponse.objects.select_related("owner").order_by("submitted_at"),
                        ),
                        Prefetch(
                            "escalations",
                            queryset=Escalation.objects.select_related("created_by", "assigned_to").order_by("created_at"),
                        ),
                        Prefetch(
                            "officer_assignments",
                            queryset=OfficerComplaintAssignment.objects.select_related(
                                "officer__user", "level"
                            ).order_by("-assigned_at"),
                        ),
                        Prefetch(
                            "escalation_events",
                            queryset=EscalationEvent.objects.select_related(
                                "from_level",
                                "to_level",
                                "from_officer__user",
                                "to_officer__user",
                                "performed_by",
                            ).order_by("created_at"),
                        ),
                        Prefetch(
                            "audit_events",
                            queryset=InvestigationAuditEvent.objects.select_related("actor").order_by("created_at"),
                        ),
                    )
                    .order_by("-submitted_at"),
                ),
            )
        )

    def get_by_report_id(self, report_id: int, request=None) -> dict[str, Any] | None:
        report = self._prefetched_report_queryset().filter(pk=report_id).first()
        if report is None:
            return None
        complaints = list(report.complaints.all())
        primary_complaint = complaints[0] if complaints else None
        return self._build_workspace_payload(
            report=report,
            complaints=complaints,
            primary_complaint=primary_complaint,
            request=request,
        )

    def get_by_complaint_id(self, complaint_id: int, request=None) -> dict[str, Any] | None:
        complaint_ref = Complaint.objects.filter(pk=complaint_id).values("id", "food_report_id").first()
        if complaint_ref is None:
            return None
        report = self._prefetched_report_queryset().filter(pk=complaint_ref["food_report_id"]).first()
        if report is None:
            return None
        complaints = list(report.complaints.all())
        primary_complaint = next((c for c in complaints if c.pk == complaint_id), None)
        if primary_complaint is None:
            primary_complaint = complaints[0] if complaints else None
        return self._build_workspace_payload(
            report=report,
            complaints=complaints,
            primary_complaint=primary_complaint,
            request=request,
        )

    @transaction.atomic
    def record_review(
        self,
        *,
        food_report: FoodReport,
        reviewer,
        decision: str,
        remarks: str,
        complaint: Complaint | None = None,
    ) -> InvestigationReview:
        cleaned_remarks = remarks.strip()
        if not cleaned_remarks:
            raise InvestigationError("Reviewer remarks must not be blank.")

        if complaint is not None and complaint.food_report_id != food_report.pk:
            raise InvestigationError("Complaint does not belong to the specified food report.")

        if complaint is None:
            complaint = food_report.complaints.order_by("-submitted_at").first()

        review = InvestigationReview.objects.create(
            food_report=food_report,
            complaint=complaint,
            reviewer=reviewer,
            decision=decision,
            remarks=cleaned_remarks,
        )

        InvestigationAuditService.record_event(
            event_type=InvestigationAuditEvent.EventType.HUMAN_REVIEW_RECORDED,
            summary=f"Human review recorded ({review.get_decision_display()}).",
            food_report=food_report,
            complaint=complaint,
            actor=reviewer,
            metadata={
                "review_id": review.pk,
                "decision": review.decision,
                "dedup_key": f"human_review:{review.pk}",
            },
        )
        return review

    # ------------------------------------------------------------------
    # Payload Builders
    # ------------------------------------------------------------------

    def _build_workspace_payload(
        self,
        *,
        report: FoodReport,
        complaints: list[Complaint],
        primary_complaint: Complaint | None,
        request=None,
    ) -> dict[str, Any]:
        ai_analysis = getattr(report, "ai_analysis", None)
        reviews = list(report.investigation_reviews.all())

        internal_escalations = (
            list(primary_complaint.escalations.all()) if primary_complaint is not None else []
        )
        officer_assignments = (
            list(primary_complaint.officer_assignments.all()) if primary_complaint is not None else []
        )
        escalation_events = (
            list(primary_complaint.escalation_events.all()) if primary_complaint is not None else []
        )
        owner_responses = (
            list(primary_complaint.owner_responses.all()) if primary_complaint is not None else []
        )

        active_officer_assignment = next(
            (a for a in officer_assignments if a.is_active),
            officer_assignments[0] if officer_assignments else None,
        )
        latest_internal_escalation = (
            internal_escalations[-1] if internal_escalations else None
        )

        # Submission timestamp integrity
        if report.status == FoodReport.Status.DRAFT:
            submitted_at_status = "not_submitted_draft"
        elif report.submitted_at is not None:
            submitted_at_status = "recorded"
        else:
            submitted_at_status = "unavailable_legacy_record"

        # AI assessment
        if ai_analysis is None:
            ai_payload = {
                "available": False,
                "status": None,
                "risk": None,
                "confidence": None,
                "concerns": [],
                "message": "",
                "model_name": None,
                "model_version": None,
                "analyzed_at": None,
                "preliminary_notice": (
                    "Preliminary visual AI assessment has not been executed for this report."
                ),
            }
        else:
            ai_payload = {
                "available": True,
                "id": ai_analysis.pk,
                "status": ai_analysis.status,
                "risk": ai_analysis.risk,
                "confidence": float(ai_analysis.confidence),
                "concerns": list(ai_analysis.concerns or []),
                "message": ai_analysis.message,
                "model_name": ai_analysis.model_name,
                "model_version": ai_analysis.model_version,
                "analyzed_at": ai_analysis.analyzed_at,
                "preliminary_notice": (
                    "Preliminary visual assessment only; this output is not proof of "
                    "contamination, a laboratory result, or a food safety certification."
                ),
            }

        # Collect audit events across report & complaint without duplicates
        audit_map: dict[int, InvestigationAuditEvent] = {}
        for evt in report.audit_events.all():
            audit_map[evt.pk] = evt
        if primary_complaint is not None:
            for evt in primary_complaint.audit_events.all():
                audit_map[evt.pk] = evt

        timeline = self._build_timeline(
            report=report,
            ai_analysis=ai_analysis,
            complaint=primary_complaint,
            owner_responses=owner_responses,
            internal_escalations=internal_escalations,
            escalation_events=escalation_events,
            audit_events=list(audit_map.values()),
        )

        # Final resolution & accountability
        final_resolution = self._build_final_resolution(
            complaint=primary_complaint,
            audit_events=list(audit_map.values()),
        )

        restaurant = report.restaurant
        return {
            "overview": {
                "case_reference": f"INV-RPT-{report.pk}",
                "food_report_id": report.pk,
                "complaint_id": primary_complaint.pk if primary_complaint else None,
                "related_complaint_ids": [c.pk for c in complaints],
                "report_status": report.status,
                "report_priority": report.priority,
                "complaint_status": primary_complaint.status if primary_complaint else None,
                "complaint_priority": primary_complaint.priority if primary_complaint else None,
                "restaurant": {
                    "id": restaurant.pk,
                    "name": restaurant.name,
                    "address": restaurant.address,
                    "city": restaurant.city,
                    "state": restaurant.state,
                    "pincode": restaurant.pincode,
                    "is_verified": restaurant.is_verified,
                    "claim_status": restaurant.claim_status,
                },
                "escalation_summary": {
                    "internal_escalation_status": (
                        latest_internal_escalation.status if latest_internal_escalation else None
                    ),
                    "internal_escalation_level": (
                        latest_internal_escalation.escalation_level
                        if latest_internal_escalation
                        else None
                    ),
                    "officer_assignment_status": (
                        active_officer_assignment.status if active_officer_assignment else None
                    ),
                    "officer_current_level": (
                        active_officer_assignment.level.order
                        if active_officer_assignment and active_officer_assignment.level_id
                        else None
                    ),
                },
            },
            "original_evidence": {
                "report_id": report.pk,
                "title": report.title,
                "description": report.description,
                "image_url": _safe_media_url(report, request=request),
                "location_lat": str(report.location_lat) if report.location_lat is not None else None,
                "location_lng": str(report.location_lng) if report.location_lng is not None else None,
                "reported_by": _serialize_actor_summary(report.customer, "CUSTOMER")
                if report.customer_id
                else None,
                "report_created_at": report.created_at,
                "report_submitted_at": report.submitted_at,
                "submitted_at_status": submitted_at_status,
            },
            "ai_assessment": ai_payload,
            "human_reviews": [
                {
                    "id": rev.pk,
                    "decision": rev.decision,
                    "decision_label": rev.get_decision_display(),
                    "remarks": rev.remarks,
                    "reviewer": _serialize_actor_summary(rev.reviewer),
                    "complaint_id": rev.complaint_id,
                    "created_at": rev.created_at,
                }
                for rev in reviews
            ],
            "complaint": (
                {
                    "id": primary_complaint.pk,
                    "title": primary_complaint.title,
                    "description": primary_complaint.description,
                    "category": primary_complaint.category,
                    "priority": primary_complaint.priority,
                    "status": primary_complaint.status,
                    "original_language": primary_complaint.original_language,
                    "resolution_notes": primary_complaint.resolution_notes,
                    "submitted_at": primary_complaint.submitted_at,
                    "updated_at": primary_complaint.updated_at,
                    "resolved_at": primary_complaint.resolved_at,
                    "customer": _serialize_actor_summary(primary_complaint.customer, "CUSTOMER")
                    if primary_complaint.customer_id
                    else None,
                }
                if primary_complaint is not None
                else None
            ),
            "restaurant_responses": [
                {
                    "id": resp.pk,
                    "owner": _serialize_actor_summary(resp.owner, "RESTAURANT_USER")
                    if resp.owner_id
                    else None,
                    "response_text": resp.response_text,
                    "submitted_at": resp.submitted_at,
                    "updated_at": resp.updated_at,
                }
                for resp in owner_responses
            ],
            "escalations": {
                "internal_escalations": [
                    {
                        "id": esc.pk,
                        "escalation_level": esc.escalation_level,
                        "status": esc.status,
                        "reason": esc.reason,
                        "resolution_notes": esc.resolution_notes,
                        "created_by": _serialize_actor_summary(esc.created_by),
                        "assigned_to": _serialize_actor_summary(esc.assigned_to),
                        "created_at": esc.created_at,
                        "updated_at": esc.updated_at,
                        "resolved_at": esc.resolved_at,
                    }
                    for esc in internal_escalations
                ],
                "officer_assignment": (
                    {
                        "id": active_officer_assignment.pk,
                        "status": active_officer_assignment.status,
                        "is_active": active_officer_assignment.is_active,
                        "current_level_order": active_officer_assignment.level.order,
                        "current_level_name": active_officer_assignment.level.name,
                        "officer": {
                            "id": active_officer_assignment.officer.pk,
                            "designation": active_officer_assignment.officer.designation,
                            "jurisdiction": active_officer_assignment.officer.jurisdiction,
                            "user": _serialize_actor_summary(
                                active_officer_assignment.officer.user
                            ),
                        },
                        "assigned_at": active_officer_assignment.assigned_at,
                        "deadline_at": active_officer_assignment.effective_deadline,
                        "hold_reason": active_officer_assignment.hold_reason,
                        "investigation_notes": active_officer_assignment.investigation_notes,
                        "action_taken": active_officer_assignment.action_taken,
                        "resolved_at": active_officer_assignment.resolved_at,
                    }
                    if active_officer_assignment is not None
                    else None
                ),
                "officer_assignments": [
                    {
                        "id": assign.pk,
                        "status": assign.status,
                        "is_active": assign.is_active,
                        "level_order": assign.level.order,
                        "level_name": assign.level.name,
                        "officer_designation": assign.officer.designation,
                        "assigned_at": assign.assigned_at,
                        "deadline_at": assign.effective_deadline,
                        "resolved_at": assign.resolved_at,
                    }
                    for assign in officer_assignments
                ],
                "escalation_events": [
                    {
                        "id": ev.pk,
                        "from_level": ev.from_level.order if ev.from_level_id else None,
                        "from_level_name": ev.from_level.name if ev.from_level_id else None,
                        "to_level": ev.to_level.order,
                        "to_level_name": ev.to_level.name,
                        "from_officer_designation": (
                            ev.from_officer.designation if ev.from_officer_id else None
                        ),
                        "to_officer_designation": (
                            ev.to_officer.designation if ev.to_officer_id else None
                        ),
                        "trigger": ev.trigger,
                        "reason": ev.reason,
                        "performed_by": _serialize_actor_summary(ev.performed_by),
                        "deadline_exceeded_at": ev.deadline_exceeded_at,
                        "created_at": ev.created_at,
                    }
                    for ev in escalation_events
                ],
            },
            "timeline": timeline,
            "final_resolution": final_resolution,
        }

    def _build_timeline(
        self,
        *,
        report: FoodReport,
        ai_analysis,
        complaint: Complaint | None,
        owner_responses: list[ComplaintResponse],
        internal_escalations: list[Escalation],
        escalation_events: list[EscalationEvent],
        audit_events: list[InvestigationAuditEvent],
    ) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        seen_dedup_keys: set[str] = set()

        for evt in audit_events:
            meta = dict(evt.metadata or {})
            dedup_key = meta.get("dedup_key")
            if dedup_key:
                seen_dedup_keys.add(dedup_key)

            # Secondary canonical dedup keys based on event type
            if evt.event_type == InvestigationAuditEvent.EventType.REPORT_SUBMITTED:
                seen_dedup_keys.add(f"report_submitted:{report.pk}")
            elif evt.event_type == InvestigationAuditEvent.EventType.COMPLAINT_CREATED and complaint:
                seen_dedup_keys.add(f"complaint_created:{complaint.pk}")
            elif evt.event_type in (
                InvestigationAuditEvent.EventType.INVESTIGATION_RESOLVED,
                InvestigationAuditEvent.EventType.INVESTIGATION_CLOSED,
            ) and complaint:
                seen_dedup_keys.add(f"complaint_resolved:{complaint.pk}")
            elif (
                evt.event_type == InvestigationAuditEvent.EventType.RESTAURANT_RESPONSE_SUBMITTED
                and meta.get("response_id")
            ):
                seen_dedup_keys.add(f"response_submitted:{meta['response_id']}")
            elif (
                evt.event_type == InvestigationAuditEvent.EventType.ESCALATION_CREATED
                and meta.get("escalation_id")
            ):
                seen_dedup_keys.add(f"escalation_created:{meta['escalation_id']}")
            elif meta.get("escalation_event_id"):
                seen_dedup_keys.add(f"escalation_event:{meta['escalation_event_id']}")

            entries.append(
                {
                    "event_id": f"audit:{evt.pk}",
                    "source": "audit_event",
                    "is_reconstructed": False,
                    "event_type": evt.event_type,
                    "summary": evt.summary,
                    "actor": _serialize_actor_summary(evt.actor, evt.actor_role),
                    "actor_role": evt.actor_role,
                    "metadata": meta,
                    "timestamp": evt.created_at,
                    "_sort_priority": 0,
                    "_sort_id": evt.pk,
                }
            )

        def _add_legacy(
            *,
            dedup_key: str,
            event_id: str,
            event_type: str,
            summary: str,
            timestamp,
            sort_id: int,
            actor=None,
            actor_role: str = "",
            metadata: dict[str, Any] | None = None,
        ) -> None:
            if timestamp is None or dedup_key in seen_dedup_keys:
                return
            seen_dedup_keys.add(dedup_key)
            entries.append(
                {
                    "event_id": event_id,
                    "source": "legacy_reconstructed",
                    "is_reconstructed": True,
                    "event_type": event_type,
                    "summary": summary,
                    "actor": _serialize_actor_summary(actor, actor_role),
                    "actor_role": actor_role,
                    "metadata": metadata or {},
                    "timestamp": timestamp,
                    "_sort_priority": 1,
                    "_sort_id": sort_id,
                }
            )

        # Report initial creation (distinct from submission)
        _add_legacy(
            dedup_key=f"report_created:{report.pk}",
            event_id=f"legacy:report_created:{report.pk}",
            event_type="REPORT_RECORD_CREATED",
            summary="Food report record created.",
            timestamp=report.created_at,
            sort_id=report.pk,
            actor=report.customer,
            actor_role="CUSTOMER" if report.customer_id else "",
        )

        if report.submitted_at is not None:
            _add_legacy(
                dedup_key=f"report_submitted:{report.pk}",
                event_id=f"legacy:report_submitted:{report.pk}",
                event_type=InvestigationAuditEvent.EventType.REPORT_SUBMITTED,
                summary="Food safety report submitted for review.",
                timestamp=report.submitted_at,
                sort_id=report.pk,
                actor=report.customer,
                actor_role="CUSTOMER" if report.customer_id else "",
            )

        if ai_analysis is not None and ai_analysis.analyzed_at is not None:
            ai_key = (
                f"ai_analysis:{ai_analysis.pk}:{ai_analysis.status}:"
                f"{ai_analysis.analyzed_at.isoformat()}"
            )
            _add_legacy(
                dedup_key=ai_key,
                event_id=f"legacy:ai:{ai_analysis.pk}",
                event_type=(
                    InvestigationAuditEvent.EventType.AI_ASSESSMENT_COMPLETED
                    if ai_analysis.status == "COMPLETED"
                    else InvestigationAuditEvent.EventType.AI_ASSESSMENT_FAILED
                ),
                summary=f"Preliminary AI assessment finished ({ai_analysis.status}).",
                timestamp=ai_analysis.analyzed_at,
                sort_id=ai_analysis.pk,
                actor=None,
                actor_role="SYSTEM",
                metadata={"risk": ai_analysis.risk, "status": ai_analysis.status},
            )

        if complaint is not None:
            _add_legacy(
                dedup_key=f"complaint_created:{complaint.pk}",
                event_id=f"legacy:complaint:{complaint.pk}",
                event_type=InvestigationAuditEvent.EventType.COMPLAINT_CREATED,
                summary=f"Customer complaint filed ({complaint.category}, {complaint.priority}).",
                timestamp=complaint.submitted_at,
                sort_id=complaint.pk,
                actor=complaint.customer,
                actor_role="CUSTOMER" if complaint.customer_id else "",
            )

            for resp in owner_responses:
                _add_legacy(
                    dedup_key=f"response_submitted:{resp.pk}",
                    event_id=f"legacy:resp_sub:{resp.pk}",
                    event_type=InvestigationAuditEvent.EventType.RESTAURANT_RESPONSE_SUBMITTED,
                    summary="Restaurant owner submitted a response.",
                    timestamp=resp.submitted_at,
                    sort_id=resp.pk,
                    actor=resp.owner,
                    actor_role="RESTAURANT_USER" if resp.owner_id else "",
                )
                if resp.updated_at and resp.updated_at > resp.submitted_at + timedelta(seconds=1):
                    upd_key = f"response_updated:{resp.pk}:{resp.updated_at.isoformat()}"
                    if f"response_updated_any:{resp.pk}" not in seen_dedup_keys:
                        _add_legacy(
                            dedup_key=upd_key,
                            event_id=f"legacy:resp_upd:{resp.pk}",
                            event_type=InvestigationAuditEvent.EventType.RESTAURANT_RESPONSE_UPDATED,
                            summary="Restaurant owner updated their response.",
                            timestamp=resp.updated_at,
                            sort_id=resp.pk,
                            actor=resp.owner,
                            actor_role="RESTAURANT_USER" if resp.owner_id else "",
                        )

            for esc in internal_escalations:
                _add_legacy(
                    dedup_key=f"escalation_created:{esc.pk}",
                    event_id=f"legacy:esc_create:{esc.pk}",
                    event_type=InvestigationAuditEvent.EventType.ESCALATION_CREATED,
                    summary=f"Internal escalation created ({esc.escalation_level}).",
                    timestamp=esc.created_at,
                    sort_id=esc.pk,
                    actor=esc.created_by,
                    actor_role=esc.created_by.role if esc.created_by_id else "",
                    metadata={"reason": esc.reason},
                )
                if esc.resolved_at is not None:
                    _add_legacy(
                        dedup_key=f"escalation_resolved:{esc.pk}",
                        event_id=f"legacy:esc_res:{esc.pk}",
                        event_type=InvestigationAuditEvent.EventType.ESCALATION_UPDATED,
                        summary=f"Internal escalation marked {esc.status}.",
                        timestamp=esc.resolved_at,
                        sort_id=esc.pk,
                        actor=None,
                        actor_role="",
                    )

            for ev in escalation_events:
                is_initial = ev.from_level_id is None
                _add_legacy(
                    dedup_key=f"escalation_event:{ev.pk}",
                    event_id=f"legacy:fso_ev:{ev.pk}",
                    event_type=(
                        InvestigationAuditEvent.EventType.OFFICER_ASSIGNED
                        if is_initial
                        else InvestigationAuditEvent.EventType.OFFICER_ESCALATED
                    ),
                    summary=(
                        f"Assigned to {ev.to_level.name}."
                        if is_initial
                        else f"Escalated from Level {ev.from_level.order} to Level {ev.to_level.order}."
                    ),
                    timestamp=ev.created_at,
                    sort_id=ev.pk,
                    actor=ev.performed_by,
                    actor_role=(ev.performed_by.role if ev.performed_by_id else "SYSTEM"),
                    metadata={"trigger": ev.trigger, "reason": ev.reason},
                )

            if complaint.resolved_at is not None:
                _add_legacy(
                    dedup_key=f"complaint_resolved:{complaint.pk}",
                    event_id=f"legacy:complaint_res:{complaint.pk}",
                    event_type=(
                        InvestigationAuditEvent.EventType.INVESTIGATION_CLOSED
                        if complaint.status == Complaint.Status.CLOSED
                        else InvestigationAuditEvent.EventType.INVESTIGATION_RESOLVED
                    ),
                    summary=f"Complaint marked {complaint.status}.",
                    timestamp=complaint.resolved_at,
                    sort_id=complaint.pk,
                    actor=complaint.resolved_by,
                    actor_role=complaint.resolved_by.role if complaint.resolved_by_id else "",
                )

        entries.sort(key=lambda item: (item["timestamp"], item["_sort_priority"], item["_sort_id"]))
        for item in entries:
            item.pop("_sort_priority", None)
            item.pop("_sort_id", None)
        return entries

    def _build_final_resolution(
        self,
        *,
        complaint: Complaint | None,
        audit_events: list[InvestigationAuditEvent],
    ) -> dict[str, Any]:
        if complaint is None:
            return {
                "is_resolved": False,
                "final_status": None,
                "resolution_notes": "",
                "resolved_at": None,
                "resolved_by": None,
                "accountability_source": "no_complaint",
            }

        is_resolved = complaint.status in (Complaint.Status.RESOLVED, Complaint.Status.CLOSED)
        if not is_resolved:
            return {
                "is_resolved": False,
                "final_status": complaint.status,
                "resolution_notes": complaint.resolution_notes,
                "resolved_at": None,
                "resolved_by": None,
                "accountability_source": "not_resolved",
            }

        if complaint.resolved_by_id is not None:
            resolved_by_payload = _serialize_actor_summary(complaint.resolved_by)
            source = "explicit_complaint_resolved_by"
        else:
            audit_actor_evt = next(
                (
                    e
                    for e in reversed(audit_events)
                    if e.event_type
                    in (
                        InvestigationAuditEvent.EventType.INVESTIGATION_RESOLVED,
                        InvestigationAuditEvent.EventType.INVESTIGATION_CLOSED,
                    )
                    and e.actor_id is not None
                ),
                None,
            )
            if audit_actor_evt is not None:
                resolved_by_payload = _serialize_actor_summary(
                    audit_actor_evt.actor, audit_actor_evt.actor_role
                )
                source = "audit_event"
            else:
                resolved_by_payload = None
                source = "unavailable_legacy_record"

        return {
            "is_resolved": True,
            "final_status": complaint.status,
            "resolution_notes": complaint.resolution_notes,
            "resolved_at": complaint.resolved_at,
            "resolved_by": resolved_by_payload,
            "accountability_source": source,
        }

