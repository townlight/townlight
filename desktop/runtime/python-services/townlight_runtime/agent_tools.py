# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The one list of actions an outside agent may take in the Windows app.

Each tool names one existing staff route. The gateway builds the tool's input
form from that route, so this list never repeats field names or limits. An
action that is not in this list cannot be reached with an agent key.

``READ`` tools look. ``DRAFT`` tools save unfinished work that a person must
still check. No tool approves, releases, publishes, sends to a resident, signs,
awards, adopts, votes, pays, refunds, deletes or changes a setting. Parks
household, participant, roster and payment routes are left out on purpose: they
hold data about children and money.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

READ = "read"
DRAFT = "draft"
ACCESS_LEVELS = (READ, DRAFT)
# A fixed value that the gateway makes for each call, such as a resident's secret.
HOST_TOKEN: Any = object()

# The part name in a key's permission, and the module that the host enables.
PARTS: Mapping[str, tuple[str, str]] = MappingProxyType({
    "records": ("townlight_records", "Records requests"),
    "meetings": ("townlight_meetings", "Meetings"),
    "notice": ("townlight_notice", "Public notices"),
    "access": ("townlight_access", "Accessibility"),
    "code": ("townlight_code", "City code"),
    "zoning": ("townlight_zoning", "Zoning"),
    "planning": ("townlight_planning", "Planning"),
    "permitting": ("townlight_permitting", "Permitting"),
    "inspections": ("townlight_inspections", "Inspections"),
    "311": ("townlight_311", "311 service requests"),
    "comms": ("townlight_comms", "City news"),
    "parks": ("townlight_parks", "Parks"),
    "boards": ("townlight_boards", "Boards and commissions"),
    "contracts": ("townlight_contracts", "Contracts"),
    "procurement": ("townlight_procurement", "Procurement"),
    "data": ("townlight_data", "Open data"),
    "budget": ("townlight_budget", "Budget"),
    "grants": ("townlight_grants", "Grants"),
    "utilities": ("townlight_utilities", "Utilities"),
    "library": ("townlight_library", "Library"),
    "elections": ("townlight_elections", "Elections"),
    "safety": ("townlight_safety", "Public safety"),
})


@dataclass(frozen=True)
class AgentTool:
    name: str
    part: str
    access: str
    method: str
    path: str
    description: str
    # Body or query fields that the host sets. The agent cannot see or send them.
    fixed: Mapping[str, Any] = field(default_factory=dict)
    # Body fields that accept fewer values from an agent than from a person.
    only: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Fields that the route leaves optional but an agent must send.
    required: tuple[str, ...] = ()
    # The body schema to use when the route takes one of several commands.
    payload_schema: str = ""
    # The command name that goes with ``payload_schema``.
    action: str = ""
    # Extra part permissions that the route itself needs.
    also_needs: tuple[str, ...] = ()

    @property
    def scope(self) -> str:
        return f"{self.part}:{self.access}"


def _read(name, part, path, description, *, method="GET", **options):
    return AgentTool(name, part, READ, method, "/desktop/v1" + path, description, **options)


def _draft(name, part, path, description, *, method="POST", **options):
    return AgentTool(name, part, DRAFT, method, "/desktop/v1" + path, description, **options)


_UNREVIEWED = {"review_state": ("draft", "follow_up")}

TOOLS: tuple[AgentTool, ...] = (
    # Records
    _read("records_list_requests", "records", "/records-requests",
          "List records requests, newest first. Use next_cursor to read the next page."),
    _read("records_get_request", "records", "/records-requests/{request_id}/view",
          "Read one records request with its notes, documents, letter draft and history."),
    _read("records_search", "records", "/records-search",
          "Search the saved records requests."),
    _read("records_get_draft_context", "records", "/requests/{request_id}/draft-context",
          "Read the facts and sources for a reply letter to one request."),
    _read("records_list_notifications", "records", "/records-notifications",
          "List the messages that wait to be sent or were sent for records requests."),
    _read("records_list_releases", "records", "/records-publications",
          "List what was released for records requests."),
    _read("records_list_incoming", "records", "/request-pile/requests",
          "List the incoming request pile with due dates and possible repeats."),
    _read("records_get_incoming", "records", "/request-pile/requests/{request_id}",
          "Read one request from the incoming pile."),
    _read("records_find_released_before", "records", "/request-pile/requests/{request_id}/released-before",
          "Find files that the city already released and that may answer this request."),
    _read("records_search_meetings", "records", "/meetings-sources/search",
          "Search permitted meeting records that may answer a request.",
          method="POST", also_needs=("meetings",)),
    _read("records_search_code", "records", "/code-sources/search",
          "Search permitted city code that may answer a request.",
          method="POST", also_needs=("code",)),
    _draft("records_create_request", "records", "/requests",
           "Log a new records request for staff. A person must check the due date."),
    _draft("records_draft_reply", "records", "/requests/{request_id}/actions",
           "Save a draft reply letter. This removes an earlier approval, and a person must approve the "
           "new letter. Read the request first and send expectedResponseSha256, the SHA-256 of the "
           "letter text you read (use the hash of an empty text when there is no letter).",
           payload_schema="DraftPayload", action="draft-records-response",
           required=("expectedResponseSha256",)),
    # Meetings
    _read("meetings_search", "meetings", "/meetings/clerk/catalog",
          "Find meetings by title or date, and agenda items that have no meeting yet.", method="POST"),
    _read("meetings_get", "meetings", "/meetings/meetings/{meeting_id}",
          "Read one meeting."),
    _read("meetings_get_proceedings", "meetings", "/meetings/meetings/{meeting_id}/proceedings",
          "Read a meeting's motions, votes, action items, packets, notices, transcripts and minutes."),
    _read("meetings_get_agenda_item", "meetings", "/meetings/agenda-items/{item_id}",
          "Read one agenda item and its review stage."),
    _read("meetings_get_publication", "meetings", "/portal/publications/{meeting_id}",
          "See what is on the city website for one meeting."),
    _read("meetings_list_recordings", "meetings", "/meetings/station/catalog",
          "List meeting recordings from Townlight Station."),
    _draft("meetings_create_meeting", "meetings", "/meetings/meetings",
           "Create a meeting for the clerk to check. It is not noticed or published."),
    _draft("meetings_create_agenda_item", "meetings", "/meetings/agenda-items",
           "Create an agenda item in the first stage. People still do every review step."),
    _draft("meetings_draft_minutes", "meetings", "/meetings/meetings/{meeting_id}/minutes/drafts",
           "Save draft minutes. Each sentence must cite a source_id from source_materials. "
           "The draft is marked as agent work and a person must adopt it."),
    # Public notices
    _read("notice_list", "notice", "/notice/notices", "List public notices and their state."),
    _read("notice_get", "notice", "/notice/notices/{notice_id}", "Read one public notice."),
    _draft("notice_create", "notice", "/notice/notices",
           "Save a draft public notice. A person must review, approve and post it."),
    _draft("notice_revise", "notice", "/notice/notices/{notice_id}/revisions",
           "Save a new draft version of a notice."),
    # Accessibility
    _read("access_list_reviews", "access", "/access/state",
          "List saved accessibility reviews."),
    _read("access_check_text", "access", "/access/review-context",
          "Check a title and text for accessibility problems. Nothing is saved as a review.",
          method="POST"),
    # City code
    _read("code_search", "code", "/code/search", "Search the city code."),
    _read("code_lookup_section", "code", "/code/lookup",
          "Read one code section, today or on an earlier date."),
    _read("code_get_citation", "code", "/code/citation", "Get the citation for one code section."),
    _read("code_get_history", "code", "/code/sections/{section_id}/history",
          "Read the earlier versions of one code section."),
    _read("code_list_sources", "code", "/code/sources", "List the code sources."),
    _read("code_workspace", "code", "/code/workspace", "Read the staff code workspace."),
    _read("code_list_notes", "code", "/code/sections/{section_id}/notes",
          "Read staff notes on one code section."),
    _read("code_list_summaries", "code", "/code/sections/{section_id}/summaries",
          "Read plain-language summaries of one code section."),
    _read("code_list_proposals", "code", "/code/connections",
          "List ordinance proposals and their council decisions."),
    _draft("code_draft_note", "code", "/code/sections/{section_id}/notes",
           "Save a draft staff note on one code section.", fixed={"status": "draft"}),
    _draft("code_draft_summary", "code", "/code/sections/{section_id}/summaries",
           "Save a draft plain-language summary. A person must approve it.", fixed={"status": "draft"}),
    # Zoning
    _read("zoning_workspace", "zoning", "/zoning/workspace",
          "Read zoning questions, rules and outlines."),
    _read("zoning_lookup_parcel", "zoning", "/zoning/parcels/lookup",
          "Find the zone of a parcel.", method="POST"),
    _read("zoning_get_code_context", "zoning", "/zoning/code-context",
          "Read the code section behind a zoning rule.", method="POST"),
    _read("zoning_get_question_history", "zoning", "/zoning/questions/{question_id}/history",
          "Read the history of one zoning question."),
    _draft("zoning_create_question", "zoning", "/zoning/questions",
           "Save a zoning question for staff. A person must give the answer.",
           fixed={"audience": "staff"}),
    _draft("zoning_create_outline", "zoning", "/zoning/outlines",
           "Save a staff outline from zoning questions."),
    # Planning
    _read("planning_list_sources", "planning", "/planning/sources", "List adopted plans."),
    _read("planning_get_plan", "planning", "/planning/revisions/{revision_id}",
          "Read one version of a plan."),
    _read("planning_search_policies", "planning", "/planning/policies/search",
          "Search plan policies.", method="POST"),
    _read("planning_list_analyses", "planning", "/planning/analyses", "List planning analyses."),
    _read("planning_get_analysis", "planning", "/planning/analyses/{analysis_id}",
          "Read one planning analysis."),
    _read("planning_list_progress", "planning", "/planning/progress/targets",
          "List plan initiatives and their progress."),
    _read("planning_list_amendments", "planning", "/planning/amendments/history",
          "List plan amendments."),
    _draft("planning_draft_initiative", "planning", "/planning/initiatives",
           "Save a planned initiative for staff to check.", fixed={"status": "planned"}),
    _draft("planning_draft_amendment", "planning", "/planning/amendments",
           "Save a draft plan amendment.", fixed={"status": "draft", "adoption_revision": None}),
    # Permitting
    _read("permitting_list_requirements", "permitting", "/permitting/requirements",
          "List permit requirement sets."),
    _read("permitting_get_requirements", "permitting", "/permitting/requirements/{revision_id}",
          "Read one permit requirement set."),
    _read("permitting_list_cases", "permitting", "/permitting/cases", "List permit intake cases."),
    _read("permitting_get_case", "permitting", "/permitting/cases/{case_id}",
          "Read one permit intake case."),
    _read("permitting_explain_pathway", "permitting", "/permitting/pathway",
          "Explain the likely permit steps for a project.", method="POST"),
    _draft("permitting_create_case", "permitting", "/permitting/cases",
           "Save a draft permit intake case.", only=_UNREVIEWED),
    _draft("permitting_revise_case", "permitting", "/permitting/cases/{case_id}/revisions",
           "Save a new draft version of a permit intake case.", only=_UNREVIEWED),
    # Inspections
    _read("inspections_list_cases", "inspections", "/inspections/cases", "List inspection cases."),
    _read("inspections_get_case", "inspections", "/inspections/cases/{case_id}",
          "Read one inspection case."),
    _read("inspections_find_repeat_cases", "inspections", "/inspections/repeat-cases",
          "Find earlier cases at the same property.", method="POST"),
    _draft("inspections_create_case", "inspections", "/inspections/cases",
           "Save a draft inspection case.", only=_UNREVIEWED),
    _draft("inspections_revise_case", "inspections", "/inspections/cases/{case_id}/revisions",
           "Save a new draft version of an inspection case.", only=_UNREVIEWED),
    # 311
    _read("311_list_requests", "311", "/service-requests/requests", "List 311 service requests."),
    _read("311_get_request", "311", "/service-requests/requests/{request_id}",
          "Read one 311 service request."),
    _read("311_list_categories", "311", "/service-requests/categories", "List 311 categories."),
    _draft("311_create_request", "311", "/service-requests/requests",
           "Log a 311 service request for staff. Use the same idempotency_key when you retry.",
           fixed={"resident_token": HOST_TOKEN}),
    _draft("311_add_internal_comment", "311", "/service-requests/requests/{request_id}/comments",
           "Add a comment that only staff can see.", fixed={"public": False}),
    # City news
    _read("comms_list_articles", "comms", "/communications/articles", "List city news articles."),
    _read("comms_get_article", "comms", "/communications/articles/{article_id}",
          "Read one city news article."),
    _read("comms_lookup_source", "comms", "/communications/sources/lookup",
          "Read the city source behind an article.", method="POST"),
    _draft("comms_create_article", "comms", "/communications/articles",
           "Save a draft news article. A person must review, approve and schedule it.",
           fixed={"access_reviewed": False}),
    _draft("comms_revise_article", "comms", "/communications/articles/{article_id}/revisions",
           "Save a new draft version of a news article.", fixed={"access_reviewed": False}),
    # Parks
    _read("parks_list_catalog", "parks", "/parks/catalog/{kind}",
          "List parks resources or programs. Set kind to resource or program."),
    _read("parks_get_catalog_item", "parks", "/parks/catalog/{kind}/{item_id}",
          "Read one parks resource or program."),
    _read("parks_list_sessions", "parks", "/parks/sessions", "List program sessions."),
    _read("parks_get_availability", "parks", "/parks/resources/{resource_id}/availability",
          "See when a parks resource is free."),
    _read("parks_list_closures", "parks", "/parks/resources/{resource_id}/closures",
          "List closures of a parks resource."),
    _read("parks_get_totals", "parks", "/parks/reports/aggregate",
          "Read parks totals. No names are in them."),
    _draft("parks_report_maintenance", "parks", "/parks/resources/{resource_id}/maintenance",
           "Report a maintenance problem. This makes a 311 service request.", also_needs=("311",)),
    # Boards, contracts, procurement, open data, budget, grants
    _read("boards_list", "boards", "/municipal-staff/boards",
          "List boards, seats and attendance."),
    _read("contracts_list", "contracts", "/municipal-staff/contracts",
          "List contracts and their dates."),
    _read("procurement_list", "procurement", "/municipal-staff/procurement",
          "List RFP drafts, proposals and awards."),
    _draft("procurement_draft_rfp", "procurement", "/municipal-staff/procurement",
           "Save a draft RFP outline."),
    _read("data_list_datasets", "data", "/municipal-staff/data",
          "List the city's open data versions."),
    _read("data_get_dataset", "data", "/municipal-staff/data/revisions/{revision_id}",
          "Read one open data version."),
    _read("budget_list", "budget", "/municipal-staff/budget", "List budget versions."),
    _read("budget_get", "budget", "/municipal-staff/budget/{revision_id}",
          "Read one budget version."),
    _draft("budget_import_draft", "budget", "/municipal-staff/budget/import",
           "Import a budget table as a new version. A person must review it and council must adopt it."),
    _read("grants_list", "grants", "/municipal-staff/grants", "List grant cases."),
    _read("grants_get", "grants", "/municipal-staff/grants/{case_id}", "Read one grant case."),
    _draft("grants_create_case", "grants", "/municipal-staff/grants",
           "Save a draft grant case with an application outline."),
    # Utilities, library, elections, safety
    _read("utilities_list_policies", "utilities", "/utilities/policies",
          "List approved utility policies."),
    # The route saves who opened the request first, so a key that may only look cannot use it.
    _draft("utilities_open_request", "utilities", "/utilities/requests/{request_id}",
           "Open one utility request and read its reply draft. The app saves who opened it first. "
           "Do this before you draft a reply.", method="GET"),
    _draft("utilities_draft_reply", "utilities", "/utilities/requests/{request_id}/draft",
           "Save a draft reply that uses an approved policy. A person must approve it."),
    _read("library_list_items", "library", "/library/items", "List library events."),
    _read("library_get_item", "library", "/library/items/{identifier}", "Read one library event."),
    _draft("library_create_item", "library", "/library/items", "Save a draft library event."),
    _draft("library_revise_item", "library", "/library/items/{identifier}/revisions",
           "Save a new draft version of a library event."),
    _read("elections_list_items", "elections", "/elections/items", "List election information items."),
    _read("elections_get_item", "elections", "/elections/items/{identifier}",
          "Read one election information item."),
    _draft("elections_create_item", "elections", "/elections/items",
           "Save a draft election information item. An elections official must approve it."),
    _draft("elections_revise_item", "elections", "/elections/items/{identifier}/revisions",
           "Save a new draft version of an election information item."),
    _read("safety_list_items", "safety", "/safety/items", "List public safety items."),
    _read("safety_get_item", "safety", "/safety/items/{identifier}", "Read one public safety item."),
    _draft("safety_create_item", "safety", "/safety/items", "Save a draft public safety item."),
    _draft("safety_revise_item", "safety", "/safety/items/{identifier}/revisions",
           "Save a new draft version of a public safety item."),
)

SCOPES: tuple[str, ...] = tuple(dict.fromkeys(tool.scope for tool in TOOLS))
