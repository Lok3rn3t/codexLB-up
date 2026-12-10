# Design

## Context

Cargo deny correctly blocks withdrawn serde releases. Other ecosystems need a complete registry and lock refresh, including build and container inputs.

## Goals / Non-Goals

Update compatible maintained dependencies and validate the complete built application. Avoid an implicit PostgreSQL major-version conversion or replacing required proxy-capable WebSocket forks.

## Decisions

Use uv, Bun, and Cargo to generate their locks; validate chart dependency metadata with Helm in Linux CI. Keep the selected maintained runtime series and align patch releases between Docker and CI. Pull selected image tags on CI and release builds so cached metadata cannot hide a patched base image.

## Risks / Trade-offs

New transitive releases can change behavior; full Linux, database, browser, native wire, container, and chart gates remain required. A package outside the supported compatibility range needs an explicit migration rather than silently widening its contract.

## Migration Plan

Merge through the dedicated dependency PR and rebuild the stable release artifacts. Existing database contents and encryption keys remain applicable. No new Alembic revision is included.
