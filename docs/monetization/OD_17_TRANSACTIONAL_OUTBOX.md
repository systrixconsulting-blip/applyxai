# OD-17 — Transactional outbox (ADR)

**Status:** **DECIDED (engineering)** — durable `domain_outbox` table + process worker  
**Date:** 2026-12-08  
**VERSION:** unchanged (`1.2.27`)

## Decision

Use a **transactional outbox** for post-payment fulfilment instead of relying solely on inline `fulfil_order` inside the payment commit path.

## Pattern

1. Business transition writes domain state (`Order` → `paid`) **and** inserts `domain_outbox` in the **same DB transaction**.
2. Immediate `process_pending` attempt runs in-process for low latency.
3. Failed / leftover `pending` rows can be retried by a worker calling `domain_outbox_service.process_pending`.

## Topics (v1)

| Topic | Payload | Handler |
|-------|---------|---------|
| `order.fulfil` | `{ order_id }` | `order_service.fulfil_order` |

## Non-goals

- Not a general event bus / Kafka replacement.
- Does not enable monetization flags or live PSP by itself.
- Does not invent new fulfilment product types beyond existing handlers (`entitlement_activation`, `live_interview`).

## Evidence

- Model: `backend/app/models/crm_ops.py` → `DomainOutbox`
- Service: `backend/app/services/domain_outbox_service.py`
- Migration: `0081`
- Wired from `order_service.mark_paid`
