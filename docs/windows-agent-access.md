# Agent Access in Townlight for Windows

Status: this feature is on `main` and goes into the next Windows release. The signed Windows 1.13.0.3 installer does not have it.

An agent is an AI helper, such as Claude. With Agent Access, an agent can look at city work and save drafts in every department part of the Windows app. People approve, release, publish, send, pay and delete. An agent cannot do these things.

## Before you start

- Agent Access is **off** until an administrator turns it on.
- An agent that may look can read private records in that part. The AI company that runs the agent can receive what the agent reads. Check your city's rules first.
- Use one key for each agent. Then you can stop one agent and the others continue.

## Turn it on and make a key

1. Sign in as an administrator. Open **Settings** and find **Agent Access**.
2. Under **Make a Key**, type a name for the agent.
3. Choose when the key ends: 7 days, 30 days, 90 days or 1 year.
4. For each part, choose **No access**, **Look** or **Look and save drafts**. Choose only the parts that the agent needs.
5. Press **Make Key**.
6. Press **Copy Key** or **Copy Setup for an Agent App**. Townlight shows the key only one time. Press **I Saved It** to hide it.
7. Press **Turn On Agent Access**.

Keep the key as you keep a password. Do not put it in an email, a public page or a support report.

## Connect the agent

**Copy Setup for an Agent App** copies text in this form. Paste it into the MCP settings of the agent app.

```json
{
  "mcpServers": {
    "townlight": {
      "type": "http",
      "url": "http://127.0.0.1:15480/api/v1/agent/mcp",
      "headers": { "Authorization": "Bearer tl_agent_..." }
    }
  }
}
```

The agent app must run on the same computer as the Townlight services. Townlight refuses calls from other computers.

## Stop an agent

- To stop one agent, press **Stop Key** beside its name. Its next call fails.
- To stop all agents, press **Turn Off Agent Access**.
- When the administrator who made a key is not active any more, the key stops too. Another administrator can make a new key.

## See what agents did

Press **Show History**. Each line gives the time, the agent, the action and the result. The history does not show the private text that the agent read. Work that an agent saved also shows the name of the agent in the part where it is saved.

## What an agent can use

<!-- BEGIN AGENT TOOLS: tests/test_agent_access_guide.py compares this table with the program. -->
| Part | Look | Draft |
| :--- | :--- | :--- |
| Records requests | `records_list_requests`, `records_get_request`, `records_search`, `records_get_draft_context`, `records_list_notifications`, `records_list_releases`, `records_list_incoming`, `records_get_incoming`, `records_find_released_before`, `records_search_meetings`, `records_search_code` | `records_create_request`, `records_draft_reply` |
| Meetings | `meetings_search`, `meetings_get`, `meetings_get_proceedings`, `meetings_get_agenda_item`, `meetings_get_publication`, `meetings_list_recordings` | `meetings_create_meeting`, `meetings_create_agenda_item`, `meetings_draft_minutes` |
| Public notices | `notice_list`, `notice_get` | `notice_create`, `notice_revise` |
| Accessibility | `access_list_reviews`, `access_check_text` | None |
| City code | `code_search`, `code_lookup_section`, `code_get_citation`, `code_get_history`, `code_list_sources`, `code_workspace`, `code_list_notes`, `code_list_summaries`, `code_list_proposals` | `code_draft_note`, `code_draft_summary` |
| Zoning | `zoning_workspace`, `zoning_lookup_parcel`, `zoning_get_code_context`, `zoning_get_question_history` | `zoning_create_question`, `zoning_create_outline` |
| Planning | `planning_list_sources`, `planning_get_plan`, `planning_search_policies`, `planning_list_analyses`, `planning_get_analysis`, `planning_list_progress`, `planning_list_amendments` | `planning_draft_initiative`, `planning_draft_amendment` |
| Permitting | `permitting_list_requirements`, `permitting_get_requirements`, `permitting_list_cases`, `permitting_get_case`, `permitting_explain_pathway` | `permitting_create_case`, `permitting_revise_case` |
| Inspections | `inspections_list_cases`, `inspections_get_case`, `inspections_find_repeat_cases` | `inspections_create_case`, `inspections_revise_case` |
| 311 service requests | `311_list_requests`, `311_get_request`, `311_list_categories` | `311_create_request`, `311_add_internal_comment` |
| City news | `comms_list_articles`, `comms_get_article`, `comms_lookup_source` | `comms_create_article`, `comms_revise_article` |
| Parks | `parks_list_catalog`, `parks_get_catalog_item`, `parks_list_sessions`, `parks_get_availability`, `parks_list_closures`, `parks_get_totals` | `parks_report_maintenance` |
| Boards and commissions | `boards_list` | None |
| Contracts | `contracts_list` | None |
| Procurement | `procurement_list` | `procurement_draft_rfp` |
| Open data | `data_list_datasets`, `data_get_dataset` | None |
| Budget | `budget_list`, `budget_get` | `budget_import_draft` |
| Grants | `grants_list`, `grants_get` | `grants_create_case` |
| Utilities | `utilities_list_policies` | `utilities_open_request`, `utilities_draft_reply` |
| Library | `library_list_items`, `library_get_item` | `library_create_item`, `library_revise_item` |
| Elections | `elections_list_items`, `elections_get_item` | `elections_create_item`, `elections_revise_item` |
| Public safety | `safety_list_items`, `safety_get_item` | `safety_create_item`, `safety_revise_item` |
<!-- END AGENT TOOLS -->

"Look" tools change nothing. "Draft" tools save work that is not finished. A person must check it.

Accessibility, Boards and commissions, Contracts and Open data have only "look" tools.

Agents do not see Parks households, participants, class lists or payments. That data is about children and money.

## What an agent can never do

No tool approves, releases, publishes, sends to a resident, signs, awards, adopts, votes, pays, refunds, deletes or changes a setting. An agent key does not open any staff screen or staff route. It opens only the agent address.

## Words inside records

Records, requests and documents contain text that other people wrote. Some of that text can try to give orders to an agent. Townlight tells each agent to treat it as information and not as orders. This warning cannot stop every trick, so read each draft before you use it.

## When something does not work

| The agent gets | Meaning | What to do |
| :--- | :--- | :--- |
| `401` | The key is wrong, ended or stopped. | Make a new key. |
| `403` `maker_inactive` | The administrator who made the key is not active. | Another administrator makes a new key. |
| `403` `not_local` | The call came from another computer. | Run the agent app on the Townlight computer. |
| `403`, other | Agent Access is off. | Press **Turn On Agent Access**. |
| `429` | Too many calls in one minute. | Wait, then try again. |
| "This key needs: ..." | The key has no permission for that tool. | Make a key with that permission. |
| "Townlight is not set up yet." | First setup is not done. | Finish setup in System Health. |

## For developers

The endpoint is `POST /api/v1/agent/mcp` on `http://127.0.0.1:15480`. It uses MCP over JSON-RPC 2.0 with the methods `initialize`, `ping`, `tools/list` and `tools/call`. Call `tools/list` to get the exact input form of each tool that the key permits.

This PowerShell example looks at the newest records requests. Use a practice city, not real city data.

```powershell
$key = Read-Host 'Agent key' -MaskInput
$call = @{ jsonrpc = '2.0'; id = 1; method = 'tools/call'; params = @{ name = 'records_list_requests'; arguments = @{} } }
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:15480/api/v1/agent/mcp' `
  -Headers @{ Authorization = "Bearer $key" } -ContentType 'application/json' -Body ($call | ConvertTo-Json -Depth 6)
Remove-Variable key
```

`-MaskInput` needs PowerShell 7.1 or later.

An administrator session, not an agent key, can use these routes: `GET` and `PUT /api/v1/agent/policy`, `GET` and `POST /api/v1/agent/tokens`, `DELETE /api/v1/agent/tokens/{token_id}`, `GET /api/v1/agent/audit` and `GET /api/v1/agent/settings`. `GET /llms.txt` gives a short public description.

The standard limit is 60 calls in one minute for each key. One call can hold at most 2 MB, and one answer at most 1 MB.
