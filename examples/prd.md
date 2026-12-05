# PRD: Quick Reorder

Owner: Grocery app squad (Basketful, a fictional grocery delivery app)
Status: Launched
Launch date: 2026-09-15

## Problem

Most of our customers buy roughly the same basket every week, but rebuilding it takes them
ten minutes of search and taps. Support tickets and app reviews keep saying the same thing:
"let me repeat last week's order". Slow basket building is the top reason for abandoned
checkouts in the September survey.

## Solution

A **Quick Reorder** button on the home screen and the order history page. One tap copies a
past order into the cart, skips unavailable items and opens a short checkout.

## Success metrics

- Increase 30-day repeat purchase rate (`repeat_rate_30d`) from 18% to 22% by 2026-11-15
- Reduce median checkout time from 94 s to under 60 s by 2026-11-15
- Reorder adoption: 25% of weekly active users use Quick Reorder by 2026-11-15
- Lift orders per weekly active user from 1.4 to 1.7 within 60 days of launch

## Guardrails

- Support tickets per 1k orders stay below 6

## Out of scope

- Scheduled (subscription) orders
- Reorder suggestions from other households

## Rollout

100% of iOS and Android users on launch day, behind the `quick_reorder` flag.
