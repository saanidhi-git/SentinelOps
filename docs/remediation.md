# Suggested fixes

After the root cause, the workflow suggests what to do about it. The suggestions come from a
fixed list in `agents/remediation_agent/playbook.py`. An LLM never invents an action.

| Root cause | Suggestion |
|---|---|
| Deployment | Roll back that exact commit |
| Memory problems | Restart, and look for the leak or a low limit |
| More traffic, high CPU | Run more copies |
| Anything else | A manual step that says where to look |
| Unclear | Look at the service by hand |

## Risk

Every action that a system could carry out gets a risk score from 0 to 1 with reasons.
Manual steps have none. The score starts with a value per kind of action and goes up when:

- the service is critical, or missing from the topology file
- other services depend on it, directly or through others
- the root cause is uncertain
- a rollback would undo a deployment that changed the database

From 0.3 the risk is medium, from 0.6 high. These numbers were chosen by judgment, not
learned from past incidents.

## Topology

`configs/topology.yaml` lists the services and what they depend on. The file in this
repository is an example: replace it with your own services, or point `TOPOLOGY_PATH` to
another file. A mistake in the file stops the start with an error.
