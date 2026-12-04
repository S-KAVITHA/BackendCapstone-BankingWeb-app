# Run 035: real code change through the Lessons Learned workflow

- Date (UTC): 2026-12-04T05:34:39Z
- Commit before the run: fba76e6
- Claude Code: 2.1.336 (Claude Code); each agent runs in a new `claude -p` session
- Servers:
  - retrieval: http://127.0.0.1:8002/mcp (HTTP) - ✔ Connected
  - storage: http://127.0.0.1:8001/mcp (HTTP) - ✔ Connected
  - coursetools: python3 /workspace/mcp/coursetools_server.py - ✔ Connected

## 1. Planner (retrieve before planning)
```
### Plan
1. **Lessons used** (retrieved from `proj-lessons` at the `internal` ceiling):
   - `lesson-transfer-validate-target-first.md`, chunk_index 0. It describes this bug. `transferFunds` debits and saves the source before it looks up the target. A missing target skips the credit silently, and the transfer record is still saved.
   - `lesson-transfer-validate-target-first.md`, chunk_index 1. It gives the fix pattern. Load both accounts first, throw if either is missing or the amount is invalid, and only then debit and credit. The class is `@Transactional`, but that only rolls back if an exception is thrown.
   - Project decisions that apply: decision-002 (Java 8) and decision-004 (central `@ControllerAdvice` handling). Both were confirmed on 2026-11-30, and their review dates (2027-02-28) have not passed.

2. **Confirmed root cause.** I read `CustomerService.transferFunds(FundsTransfer)` at about lines 111-131 of `src/main/java/com/example/demo/service/CustomerService.java`.
   - It sets the created date.
   - It calls `findById` on the source and, inside `if (isPresent())`, debits and saves it.
   - It then calls `findById` on the target and, inside `if (isPresent())`, credits and saves it.
   - It always ends with `transferRepository.save(fundstransfer)`.
   - There is no amount check, so zero and negative amounts pass. A negative amount reverses the direction of the transfer.

3. **Edit only the `transferFunds` method.** Do not touch `depositAccount` or `withdrawAccount`, which have the same silent-skip pattern. They are out of scope under criterion (c). Rewrite the body in this order:
   1. Validate the amount first. If `fundstransfer.getAmount()` is `<= 0`, throw an exception. Do this before any repository call and before `setCreatedDate`, so nothing is mutated.
   2. Load the source with `accountRepository.findById(fundstransfer.getFromAcctNo())`. If it is absent, throw a not-found exception. Do not debit yet.
   3. Load the target with `accountRepository.findById(fundstransfer.getToAcctNo())`. If it is absent, throw a not-found exception. Do not debit yet.
   4. Only after both accounts are loaded, set the created date, subtract the amount from the source, and add it to the target. Then save both accounts and return `transferRepository.save(fundstransfer)`.
   - This satisfies (a) and (b). Every exception is thrown before the first `setBalance` or `save`, and `@Transactional` rolls back on the runtime exception.

4. **Exception type.** Use `org.springframework.web.server.ResponseStatusException`. Use `HttpStatus.NOT_FOUND` for a missing account and `HttpStatus.BAD_REQUEST` for an amount `<= 0`. This is the type that `mcp/run_lessons_code_change.sh` suggests. Add only the imports needed, `ResponseStatusException` and `HttpStatus`. Those imports sit outside the method, which is a minimal and unavoidable exception to (c).

5. **Java 8 compatibility** (criterion d). Use only Java 8 constructs: `Optional.isPresent()`, `get()` or `orElseThrow(() -> ...)`, and plain `if` statements. Do not use `var`, `Optional.isEmpty()`, `Optional.orElseThrow()` with no arguments, or `List.of`.

6. **Tests.** Add tests under `src/test/java` (decision-001, and the lesson's advice to add a unit test for a missing target). Cover a missing target, a missing source, and an amount of 0 or less. Each test should assert that an exception is thrown, that `accountRepository.save` is never called, and that `transferRepository.save` is never called. Add a happy-path test as well. This is a separate file, so `CustomerService` still changes only in `transferFunds`. If tests are out of scope for the Implementer, drop this step.

7. **Open questions** (not guessed at):
   - I did not read the `@ControllerAdvice` handler, so I haven't confirmed it maps `ResponseStatusException` to the right status. Spring handles it by default, but decision-004 asks for central handling. The Implementer should check the handler and, if needed, add a mapping in a separate file.
   - I did not read `FundsTransfer`, so the type of `getAmount()` is unknown. It may be a primitive `double` or `long`, or a boxed `Double`. If it is boxed, add a null check so a null amount doesn't cause an NPE.
   - The task didn't ask for an insufficient-funds check. The lesson mentions that the source balance should cover the amount, but criterion (b) doesn't require it, so I left it out. Please confirm.
   - No existing test file for `CustomerService` turned up in my search. The only match was `CustomerControllerTest.java`, which mocks the service. The Implementer should decide the new test file's name and location.

### Files to change
- `src/main/java/com/example/demo/service/CustomerService.java` — change only the `transferFunds(FundsTransfer)` method. Validate the amount first. Load the source and target accounts and throw `ResponseStatusException` if either is missing. Only then apply the debit and credit, and save the accounts and the transfer record. Add the two imports for `ResponseStatusException` and `HttpStatus`. Keep the code Java 8 compatible.
- `src/test/java/com/example/demo/service/CustomerServiceTransferFundsTest.java` (new, optional) — unit tests for a missing target, a missing source, an amount `<= 0`, and the happy path. They should assert that no balance is changed and no transfer record is saved on failure.
- `src/main/java/com/example/demo/**/<existing @ControllerAdvice handler>` (conditional) — touch it only if it does not already return a readable status for `ResponseStatusException`. The path is unconfirmed.
```
## 2. Implementer (code change + storage write)
```
I rewrote `transferFunds` in `CustomerService.java`. I did not run or compile anything, in line with the Implementer role.

**What changed:**
- **Amount check:** an amount `<= 0` now throws `ResponseStatusException` with `BAD_REQUEST`. This runs before any repository call or mutation.
- **Account loading:** both accounts are loaded with `findById` before anything changes. A missing source or target throws `ResponseStatusException` with `NOT_FOUND`.
- **Debit and credit:** only after both accounts load does it set the created date, debit the source, credit the target, save both accounts and save the transfer record.
- **Imports:** I added `org.springframework.http.HttpStatus` and `org.springframework.web.server.ResponseStatusException`.
- **Scope and Java 8:** no other method changed, and the code uses only Java 8 constructs.

**Acceptance criteria:**
- **(a):** both accounts are loaded before the first balance change.
- **(b):** every exception is thrown before the first `setBalance` or `save`, so no balance changes and no transfer record is saved.
- **(c):** only `transferFunds` and the two imports changed.
- **(d):** Java 8 compatible.

**Not done:**
- **Tests:** I skipped the optional test file, because your instructions limited the edit to `CustomerService.java`.
- **`@ControllerAdvice` handler:** I did not check it, for the same reason. Spring handles `ResponseStatusException` by default, but whether the handler maps it per decision-004 is still unconfirmed.
- **Null amount:** the Planner's null-check concern doesn't apply. `FundsTransfer.getAmount()` returns a primitive `float`, so I added no null check.
- **NaN amount:** a `NaN` amount would pass the `<= 0` guard. I left that alone because the criteria cover only `<= 0`.

**Memory scope:** `.memory/SCOPE.md` names the project "BankingProject_Backend" and the repo `/workspace`. That differs from the "BackendCapstone-BankingWeb-app" name in my instructions. I treated it as the same repository because the path matches. Please confirm if that is wrong.

**Storage entry:** `ce754111-dc8c-441f-aa61-d0931426ea4c`. It was written once with the requested project, type, classification and role.
```
## Code diff produced by the implementer
```diff
diff --git a/src/main/java/com/example/demo/service/CustomerService.java b/src/main/java/com/example/demo/service/CustomerService.java
index f6462fd..1da9a77 100644
--- a/src/main/java/com/example/demo/service/CustomerService.java
+++ b/src/main/java/com/example/demo/service/CustomerService.java
@@ -3,8 +3,10 @@ package com.example.demo.service;
 import com.example.demo.model.*;
 import com.example.demo.repository.*;
 import org.springframework.beans.factory.annotation.Autowired;
+import org.springframework.http.HttpStatus;
 import org.springframework.stereotype.Service;
 import org.springframework.transaction.annotation.Transactional;
+import org.springframework.web.server.ResponseStatusException;
 import java.time.LocalDate;
 import java.util.Collection;
 import java.util.List;
@@ -109,24 +111,36 @@ public class CustomerService {
 	}
 
 	public FundsTransfer transferFunds(FundsTransfer fundstransfer) {
-		fundstransfer.setCreatedDate(LocalDate.now());
+		// Validate the amount before any repository call or mutation
+		if (fundstransfer.getAmount() <= 0) {
+			throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Transfer amount must be greater than zero");
+		}
 
-		// Process Debit from source
+		// Load both accounts first; nothing is changed until both exist
 		Optional<Account> fetchFAcct = accountRepository.findById(fundstransfer.getFromAcctNo());
-		if (fetchFAcct.isPresent()) {
-			Account fromAcct = fetchFAcct.get();
-			fromAcct.setBalance(fromAcct.getBalance() - fundstransfer.getAmount());
-			accountRepository.save(fromAcct);
+		if (!fetchFAcct.isPresent()) {
+			throw new ResponseStatusException(HttpStatus.NOT_FOUND,
+					"Source account not found: " + fundstransfer.getFromAcctNo());
 		}
-
-		// Process Credit to target
 		Optional<Account> fetchTAcct = accountRepository.findById(fundstransfer.getToAcctNo());
-		if (fetchTAcct.isPresent()) {
-			Account toAcct = fetchTAcct.get();
-			toAcct.setBalance(toAcct.getBalance() + fundstransfer.getAmount());
-			accountRepository.save(toAcct);
+		if (!fetchTAcct.isPresent()) {
+			throw new ResponseStatusException(HttpStatus.NOT_FOUND,
+					"Target account not found: " + fundstransfer.getToAcctNo());
 		}
 
+		Account fromAcct = fetchFAcct.get();
+		Account toAcct = fetchTAcct.get();
+
+		fundstransfer.setCreatedDate(LocalDate.now());
+
+		// Process Debit from source
+		fromAcct.setBalance(fromAcct.getBalance() - fundstransfer.getAmount());
+		accountRepository.save(fromAcct);
+
+		// Process Credit to target
+		toAcct.setBalance(toAcct.getBalance() + fundstransfer.getAmount());
+		accountRepository.save(toAcct);
+
 		return transferRepository.save(fundstransfer);
 	}
 
```
## Audit entry for the implementer's write
```
{"calling_role": "implementer", "classification": "internal", "entry_id": "ce754111-dc8c-441f-aa61-d0931426ea4c", "operation": "write_entry", "project_id": "proj-lessons", "timestamp": "2026-12-04T05:35:54.750409+00:00"}
```
## 3. Reviewer (evaluates the change with retrieved standards)
```
## Review of `transferFunds`: ready for testing, with non-blocking follow-ups

The change meets all four criteria. I found no blocking defects. I read the current file rather than only the diff, and the method in the file matches the diff. I did not modify any files.

### Memory checks
- **Scope file:** `.memory/SCOPE.md` names the project `BankingProject_Backend`. My brief calls it `BackendCapstone-BankingWeb-app`. The repo path (`/workspace`) and the `pom.xml` artifactId match `BankingProject_Backend`, so I treated them as the same project. Please confirm that.
- **Review dates:** Decisions 001 to 005 have a review date of 2027-02-28, which has not passed. I applied decision-002 (Java 8) and decision-004 (central `@ControllerAdvice`).

### Lessons applied
- **`lesson-transfer-validate-target-first.md`, chunk_index 1:** Check all preconditions before the first write. Both accounts must exist and the amount must be positive. Throw an exception instead of silently skipping with `if (isPresent())`. The change follows this. The same chunk also asks for an exception handled through `@ControllerAdvice`, and for a unit test covering a missing target account. Neither is present (see findings 3 and 4).
- **`lesson-transfer-validate-target-first.md`, chunk_index 0:** This describes the original bug. The old code debited and saved the source, skipped the credit when the target was missing, and still saved the transfer record. The new code removes that path.
- **`lesson-slf4j-not-println.md`, chunk_index 2:** This asks for Java 8 compatibility and no `println`. The method adds no logging and no `println`, so it is not violated.

### Verdicts

| Criterion | Verdict | Evidence |
|---|---|---|
| (a) Both accounts loaded before any balance change | **Approve** | Both `findById` calls and both `isPresent` checks come before any `setBalance` or `save`. The first mutation is `fundstransfer.setCreatedDate`, and that is not a balance change. |
| (b) Missing account or amount <= 0 raises an exception, changes no balance, saves no transfer record | **Approve** | Amount <= 0 throws 400 before any repository call. A missing source or target throws 404 before any write. `transferRepository.save` is reached only after both accounts are debited and credited. `ResponseStatusException` is a `RuntimeException`, so the class-level `@Transactional` would roll back anyway. |
| (c) Only `transferFunds` changes | **Approve, with a note** | `depositAccount`, `withdrawAccount` and the other methods are unchanged. The two new imports (`HttpStatus`, `ResponseStatusException`) are outside the method but required by it, and the task allowed "only the imports you need". |
| (d) Java 8 compatible | **Approve** | The code uses `Optional.isPresent()` and no Java 9+ APIs such as `Optional.isEmpty()` or `var`. The `pom.xml` sets `java.version` to 1.8 and Spring Boot 2.1.6, which includes `ResponseStatusException` (Spring 5.0+). |

### Claims in storage entry `ce754111-…`
All claims check out against the code.
- **File, method and imports:** The method and file are correct. The only other change is the two named imports.
- **Order of operations:** The behaviour description is accurate. The amount check comes first, then both loads and the not-found throws, then the date, debit, credit, both account saves and the transfer save.
- **Java 8:** Confirmed.
- **`float` amount:** `FundsTransfer` declares `private float amount;` and `getAmount()` returns a primitive `float`. A null check is therefore unnecessary, as the entry says.
- **NaN:** `Float.NaN <= 0` is false, so a NaN amount passes the guard. The entry states this itself.

The entry does not mention the account-number null case (finding 2), the missing test, or the lack of a `@ControllerAdvice`.

### Findings (none blocking)
1. **NaN amount passes the guard (recommended fix).** A NaN transfer would set both balances to NaN and save the transfer. Changing the guard to `if (!(fundstransfer.getAmount() > 0))` rejects NaN too. This sits at the edge of criterion (b), which says only "<= 0", so I did not reject on it. Jackson will not normally deserialize NaN from JSON, so the risk is low.
2. **Null account numbers.** `getFromAcctNo()` and `getToAcctNo()` are boxed `Long`. A null value makes `findById(null)` throw an `IllegalArgumentException`, wrapped by Spring as an `InvalidDataAccessApiUsageException`. That still happens before any write, so (b) holds, but the client gets a 500 instead of a 400. Optional improvement.
3. **No `@ControllerAdvice` exists in `src/main`.** Decision-004 and the lesson call for central handling. `ResponseStatusException` is still mapped to 400 and 404 by Spring's default resolver, so the behaviour is correct. The decision is not met, and the bug report suggests introducing the handler. This is a separate task, and adding it would break criterion (c).
4. **No test was added.** The lesson asks for a unit test under `src/test/java` for a missing target account. The existing tests mock `CustomerService` in the controller tests, so none exercise this logic. The Tester should add service-level tests that use a mock `AccountRepository` and `FundsTransferRepository`:
   - missing target account;
   - missing source account;
   - amount 0 and a negative amount;
   - a valid transfer, with both balances updated and the transfer saved;
   - for each failure case, `verify(..., never()).save(...)` on both repositories.
5. **Out of scope, noted only.**
   - Insufficient source balance is not checked. The lesson mentions it, but the acceptance criteria do not.
   - `depositAccount` and `withdrawAccount` still use the silent `isPresent` skip.
   - A transfer with the same source and target account is not rejected.

### Readiness decision
**Ready for testing.** The Implementer should consider finding 1 as a one-line hardening if scope allows. Findings 3 to 5 should be tracked as separate tasks.
```
## Build check
```
[[1;34mINFO[m] Scanning for projects...
[[1;34mINFO[m] 
[[1;34mINFO[m] [1m-----------------< [0;36mcom.example:BankingProject_Backend[0;1m >-----------------[m
[[1;34mINFO[m] [1mBuilding BankingProject_Backend 0.0.1-SNAPSHOT[m
[[1;34mINFO[m]   from pom.xml
[[1;34mINFO[m] [1m--------------------------------[ jar ]---------------------------------[m
[[1;34mINFO[m] 
[[1;34mINFO[m] [1m--- [0;32mresources:3.1.0:resources[m [1m(default-resources)[m @ [36mBankingProject_Backend[0;1m ---[m
[[1;34mINFO[m] Using 'UTF-8' encoding to copy filtered resources.
[[1;34mINFO[m] Copying 1 resource
[[1;34mINFO[m] Copying 0 resource
[[1;34mINFO[m] 
[[1;34mINFO[m] [1m--- [0;32mcompiler:3.8.1:compile[m [1m(default-compile)[m @ [36mBankingProject_Backend[0;1m ---[m
[[1;34mINFO[m] Changes detected - recompiling the module!
[[1;34mINFO[m] Compiling 17 source files to /workspace/target/classes
[[1;34mINFO[m] [1m------------------------------------------------------------------------[m
[[1;34mINFO[m] [1;32mBUILD SUCCESS[m
[[1;34mINFO[m] [1m------------------------------------------------------------------------[m
[[1;34mINFO[m] Total time:  8.252 s
[[1;34mINFO[m] Finished at: 2026-12-04T05:37:34Z
[[1;34mINFO[m] [1m------------------------------------------------------------------------[m
mvn compile: OK
```
- Finished (UTC): 2026-12-04T05:37:34Z
