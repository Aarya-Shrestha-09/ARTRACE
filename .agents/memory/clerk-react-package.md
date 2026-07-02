---
name: Clerk React package conventions
description: Which Clerk package to use and which exports are available in this project
---

## Rule
Use `@clerk/react` (NOT `@clerk/clerk-react`) throughout the lablink frontend.

## Exports available in @clerk/react
- `ClerkProvider`, `SignIn`, `SignUp`
- `Show` — use `<Show when="signed-in">` / `<Show when="signed-out">` instead of `<SignedIn>` / `<SignedOut>`
- `UserButton`, `useUser`, `useAuth`, `useClerk`
- Does NOT export `SignedIn` or `SignedOut`

## Internal helpers
- `publishableKeyFromHost` comes from `@clerk/react/internal`

**Why:** `@clerk/react` v5+ replaced `SignedIn`/`SignedOut` with the unified `Show` component. Importing `SignedIn` from `@clerk/react` causes a runtime error: "does not provide an export named 'SignedIn'".

**How to apply:** Any time auth-conditional rendering is needed, use `<Show when="signed-in">` or `<Show when="signed-out">` from `@clerk/react`.
