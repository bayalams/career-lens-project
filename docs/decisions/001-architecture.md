# ADR-001: Incremental service architecture

Status: Accepted (architecture direction); implementation details remain open.

## Context

CareerLens is initially a local, single-user portfolio project. It should be useful early and grow incrementally, without building all services at once.

## Decision

Use a microservices architecture as the target direction. Start with one job service containing ingestion and processing. Use Python and introduce PostgreSQL running in Docker when persistent storage is needed. Greenhouse is the first source to explore.

## Trade-offs

Independent services can later be deployed and evolved separately but introduce networking, service coordination and operational complexity. Starting with one service defers those costs until there is a concrete need.

## Deferred decisions

HTTP client, data validation, database schema, scheduling, inter-service communication, API framework, service data ownership, and further connectors. The initial Python package layout and minimum version are provisional setup defaults.
