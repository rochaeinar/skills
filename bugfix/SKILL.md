---
name: bugfix
description: Fix a bug or crash (e.g. a Play Console stack trace) in this app the mandatory way - find the root cause, extract the logic into a pure-Java class, add JUnit regression tests that fail on the old behavior, and verify. Use for any bug fix, crash report or "this doesn't work" request in this repo.
---

# Bug fix workflow

Every bug fix in this repo ships with unit tests (see "Bug Fix Rule" in CLAUDE.md). Follow these steps in order.

## 1. Root cause, not symptom

- Read every frame of the stack trace that is in `com.timeless.bible`, plus the code that produces the data involved (e.g. where a list is loaded, not only where it is read).
- Ask "under which real-world state does this happen?" and confirm it in code (preferences, fallbacks, languages, missing modules, lifecycle/threads).
- Look for sibling bugs in the same code path (stale state, sentinel values, `NO_POSITION`, null context) and fix them in the same change.
- Explain the cause to the user before or together with the fix.

## 2. Make the logic testable

Unit tests are plain JUnit 4 on the JVM (no Mockito, no Robolectric). Android classes (`View`, `Context`, `Fragment`) throw "Stub!" there.

- Move the decision logic out of the Fragment/Adapter/callback/DB model into a small public class in the same package, with no Android dependencies.
- Replace dependencies with a tiny interface (e.g. `BibleOrder.ModuleLookup`, `ExplanationModuleFilter.ChapterCoverage`) and pass a lambda from the caller.
- `MODULE` and other `containers/` entities can be created in tests with `new` + `setId(...)`. Constants like `RecyclerView.NO_POSITION` are fine.
- Keep the Android class as a thin caller.

## 3. Write the regression test

- In `app/src/test/java/<same package>/<ClassName>Test.java`.
- Class Javadoc: the exception, the crashing frame, the root cause and the real scenario that triggers it.
- One test reproducing the exact crash scenario, using realistic data (real module ids/names when relevant), plus edge cases: empty input, missing items, ordering, stale state.
- Test names: `whatHappens_whenCondition`.

## 4. Prove the test catches the bug

- Run only the new test while iterating: `./gradlew :app:testDebugUnitTest --tests '*<ClassName>Test'`.
- Temporarily reintroduce the old behavior in the extracted class (back up the file to the scratchpad first), confirm the relevant tests FAIL, then restore it and confirm they pass. If the old code can't be expressed in the new class, say so and rely on a device reproduction instead.

## 5. Verify

- Full suite: `./gradlew :app:testDebugUnitTest`, all green.
- `./gradlew :app:compileDebugJavaWithJavac` if production code changed outside the tested class.
- If a device is connected and the bug is reproducible on it, follow "Device Testing (adb)" in CLAUDE.md: reproduce on the old build first, then verify the fix. Back up and restore any device data you touch.
- Preserve each file's line endings (most sources are CRLF).

## 6. Report

Root cause, what changed, the tests added (and that they fail on the old behavior), test/device results, and anything not verified. Don't commit unless asked.
