// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors
//! Fixed transport for the administrator's agent access screen. Callers cannot
//! select a URL, path, method, or credentials.
use reqwest::Method;
use serde::Deserialize;
use serde_json::Value;

use crate::domain_client::{send, DomainError};

const BASE: &str = "/api/v1/agent";

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "kebab-case", deny_unknown_fields)]
pub enum AgentAccessRequest {
    Settings {},
    History {},
    SavePolicy { payload: Value },
    MakeKey { payload: Value },
    StopKey { token_id: String },
}

fn plan(request: AgentAccessRequest) -> Result<(Method, String, Option<Value>), DomainError> {
    Ok(match request {
        AgentAccessRequest::Settings {} => (Method::GET, format!("{BASE}/settings"), None),
        AgentAccessRequest::History {} => (Method::GET, format!("{BASE}/audit"), None),
        AgentAccessRequest::SavePolicy { payload } => {
            (Method::PUT, format!("{BASE}/policy"), Some(payload))
        }
        AgentAccessRequest::MakeKey { payload } => {
            (Method::POST, format!("{BASE}/tokens"), Some(payload))
        }
        AgentAccessRequest::StopKey { token_id } => {
            if token_id.is_empty()
                || token_id.len() > 80
                || !token_id
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
            {
                return Err(DomainError::new(
                    "invalid-agent-key",
                    "This agent key is not valid. Refresh and try again.",
                    false,
                ));
            }
            (Method::DELETE, format!("{BASE}/tokens/{token_id}"), None)
        }
    })
}

pub async fn execute(request: AgentAccessRequest, proof: &str) -> Result<Value, DomainError> {
    let (method, path, body) = plan(request)?;
    send(method, path, body, proof).await
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn planned(value: Value) -> Option<(Method, String, Option<Value>)> {
        plan(serde_json::from_value(value).ok()?).ok()
    }

    #[test]
    fn agent_access_uses_only_fixed_paths() {
        let policy = json!({"delegated_agents_enabled": true});
        let cases = [
            (
                json!({"operation": "settings"}),
                Method::GET,
                "settings",
                None,
            ),
            (json!({"operation": "history"}), Method::GET, "audit", None),
            (
                json!({"operation": "save-policy", "payload": policy}),
                Method::PUT,
                "policy",
                Some(policy.clone()),
            ),
            (
                json!({"operation": "make-key", "payload": {"name": "a"}}),
                Method::POST,
                "tokens",
                Some(json!({"name": "a"})),
            ),
            (
                json!({"operation": "stop-key", "token_id": "a_b-1"}),
                Method::DELETE,
                "tokens/a_b-1",
                None,
            ),
        ];
        for (input, method, path, body) in cases {
            assert_eq!(
                planned(input),
                Some((method, format!("/api/v1/agent/{path}"), body))
            );
        }
    }

    #[test]
    fn agent_access_refuses_other_paths_and_fields() {
        for token_id in ["", "../policy", "a/b", "a?b", "a%2Fb", &"a".repeat(81)] {
            assert!(planned(json!({"operation": "stop-key", "token_id": token_id})).is_none());
        }
        assert!(planned(json!({"operation": "settings", "path": "/x"})).is_none());
        assert!(planned(json!({"operation": "mcp"})).is_none());
    }
}
