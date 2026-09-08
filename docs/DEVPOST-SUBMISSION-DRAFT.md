# Devpost submission draft

## Title
Studio Cinema Control by HIOP

## One-line description
A governed studio control plane where Gemini directs autonomous production, HIOP controls what agents may do or access, and ClickHouse records the production telemetry through MCP.

## Inspiration
Autonomous AI can increasingly plan and coordinate production work, but a capable agent should not automatically be able to execute every action it can propose. Film and media production make that control problem visible: releases, budgets, assets, approvals, and downstream actions need explicit permission and evidence.

## What it does
Gemini acts as the autonomous Director and creates a production plan through Google's Agent Development Kit. HIOP acts as the Studio Head. After the plan is returned, HIOP evaluates the requested consequential effect server-side. The decision is `PERMIT`, `DENY`, or `PERMIT_WITH_APPROVAL`.

A high-risk request returns `PERMIT_WITH_APPROVAL` and **does not dispatch**. Human approval is recorded only as a bounded fact tied to the tenant, trace, and requested effect. The request then re-enters HIOP for a fresh permission decision. Only a fresh `PERMIT` may dispatch the action to the governed release queue. Fossil then creates the evidence receipt.

The authority decision, approval fact, fresh decision, dispatch, and receipt are recorded as production telemetry in ClickHouse through the official `mcp-clickhouse` MCP server under the same trace ID.

## How we built it
- Google Agent Development Kit (`google-adk`) and Gemini for the Director.
- FastAPI for the governed application API.
- HIOP deterministic effect-authority layer for permissions and approval gating.
- HMAC-bound approval facts and SQLite-backed replay/duplicate-effect prevention.
- Official ClickHouse `mcp-clickhouse` server for runtime telemetry I/O.
- ClickHouse for the governed production lifecycle event store.
- Cinematic web interface for the live studio-control experience.
- Google Cloud / Cloud Run target for the hosted application.

## Challenge we ran into
The central design challenge was keeping model intelligence separate from execution permission. The model can propose a sophisticated production plan, but the control plane has to remain deterministic and fail closed. We therefore made approval a fact rather than a direct execution trigger and require a fresh server-side decision before dispatch.

## Accomplishments
- A visible `PERMIT_WITH_APPROVAL → NO DISPATCH` control boundary.
- Fresh decision after human approval instead of approval-as-execution.
- Permission delta remains zero across the workflow.
- Traceable Fossil receipt after dispatch.
- Runtime ClickHouse telemetry through the official MCP server.
- Duplicate-effect and approval replay controls.

## What we learned
Agent capability and agent permission are different systems. Observability becomes more valuable when it records not only what an agent did, but also what it requested, what policy decided, what approval fact changed the context, and why execution was or was not allowed.

## What's next
Extend the same governed production pattern to richer asset systems, editing pipelines, studio operations, and additional authorized production tools while preserving the same identity → verification → permission → execution → evidence boundary.
