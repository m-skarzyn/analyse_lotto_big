# VS Code multi-root workbench setup

This note records the setup for using repository-specific custom agents in a
VS Code multi-root workspace, including the Copilot agent workflow used by
`analyse_lotto_big`.

## What changed in this session

- Added repository-scoped planner, developer, and reviewer agents under
  `.github/agents/`.
- The agents refer to `ai_context/PROJECT_CONTEXT.txt`, identify their
  repository as the project root, and restrict their instructions to that
  repository.
- Replaced legacy `handoffs` frontmatter with Copilot's
  `request_agent_handoff` tool instructions. All three agents include that
  tool in their restricted `tools` lists.
- No VS Code User settings, `.code-workspace` file, or repository
  `.vscode/settings.json` was changed in this session.

## Multi-root workspace

1. Add each repository as its own folder in a saved multi-root workspace.
2. Keep each repository's agents under that repository's
   `.github/agents/*.agent.md` directory, and keep project context files inside
   their corresponding repository.
3. In Chat, use the session associated with the repository you want to work
   on. The Agent Customizations editor shows customizations for the selected
   session; it is not a combined listing for every open session.
4. Give each repository's agents distinct names. Handoff targets are resolved
   by agent name among the user-invocable agents available to the current
   session. Include the intended repository in handoff prompts as an additional
   guard.

A separate multi-root workspace setting is not required just to discover
agents stored in each repository's native `.github/agents` directory.
`chat.useCustomizationsInParentRepositories` is for monorepo/parent-repository
discovery; it is not required for sibling repositories opened as workspace
folders. Avoid broad custom agent file locations when repository separation is
important. Prompt instructions are not an access-control boundary: tools in a
multi-root session may still be able to access other roots.

## Enable Copilot handoffs

Set this in VS Code User settings (or a suitable workspace settings file):

```json
{
  "chat.agentHost.handoffs.enabled": true
}
```

Then start a new Copilot chat. For agents with a restricted `tools` list,
include `request_agent_handoff` in that list. Keep the session on the Copilot
harness; `target: github-copilot` selects the frontmatter schema for editor
validation but does not itself switch the active harness.

At the end of its work, an agent calls `request_agent_handoff` with one to five
choices. Each choice has a `label`, an available user-invocable `agent` name,
and a `prompt`. VS Code presents the choice to the user; accepting it switches
agents and sends the prompt in the same chat. This is an interactive handoff,
not an automatic loop, and it is not offered inside subagent tasks or
non-interactive runs.

The current definitions implement this workflow:

- Start by chatting with `lotto-big-planner`. It reads project context and
  relevant code, prepares a plan without editing, then offers **Refine Plan and
  Implement** to `lotto-big-developer`.
- `lotto-big-developer` checks/refines the Planner's plan before implementing.
  If no Planner plan is present for a substantive task, it offers
  **Prepare Implementation Plan** to `lotto-big-planner` instead of starting
  implementation.
- After implementation, `lotto-big-developer` offers **Send to Review** to
  `lotto-big-reviewer`.
- `lotto-big-reviewer` offers **Report Issues to Developer** or **Approve**,
  both to `lotto-big-developer`.

The handoff choices are created when the agent calls the tool; they are not
static frontmatter buttons. Each accepted handoff switches the active agent
and sends its prompt in the same chat.

### Approve the Planner's plan

After the Planner presents a plan you want to proceed with, tell it:

> The plan looks good. Hand it off to `lotto-big-developer` for refinement and implementation.

Then accept the **Refine Plan and Implement** handoff card in VS Code. This
switches to the Developer and sends the plan along with the handoff prompt.

## Version check made for this setup

The `code` CLI available during this session reported VS Code `1.151.1`.
`code --list-extensions --show-versions` did not list GitHub Copilot or
Copilot Chat, so the Copilot extension version for the VS Code profile used by
the user could not be verified from this environment. Check
**Extensions: Show Installed Extensions** in the actual VS Code profile and
confirm that the Copilot Chat extension is installed and current.

The agent fields and handoff tool usage were checked against the official
[VS Code custom agent file reference](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference)
and [custom agent handoff guide](https://code.visualstudio.com/docs/agent-customization/custom-agents#_offer-handoffs-in-agent-host-sessions).
