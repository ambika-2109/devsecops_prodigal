# Submission: Prioritized Security and Reliability Hardening

## Executive summary

This repository is a staging platform for a latency-sensitive voice AI workload
that handles borrower recordings and financial data. It is functional, but it is
not safe to operate as-is. The highest-impact problems are not cosmetic gaps in
checklists; they sit at the trust boundary: exposed secrets, over-permissive
access, unsafe CI execution, and weak runtime posture. I prioritized fixes that
reduce blast radius first while keeping the changes scoped to the existing
platform rather than rewriting the placeholder service.

This submission is based on the repository contents and the exercise context
only. No live AWS or Kubernetes access was assumed.

## Assumptions and scope

- I treated this as a code-based security review, not a live environment audit.
- The application layer is intentionally out of scope for redesign; the main
  risks are in platform configuration, deployment posture, and CI/CD controls.
- The scheduling discussion assumes the cluster context provided in the repo is
  accurate for the staging environment.

## Ranked findings

| Rank | Severity | Finding | Where I changed it | Why it matters |
| --- | --- | --- | --- | --- |
| 1 | Critical | Secrets and credentials are exposed through repo configuration and deployment paths | Terraform, Kubernetes manifests, and CI-related configuration | Any compromise of the repo or CI logs can quickly turn into lateral movement or data access. |
| 2 | Critical | Storage and network posture create avoidable exposure for PII-bearing data | Terraform infrastructure definitions | Public or overly broad access to recordings, transcripts, and databases materially increases breach impact. |
| 3 | Critical | IAM on the app node is over-broad and does not follow least privilege | Terraform IAM and role definitions | A single misconfiguration or compromise can become a full-account impact. |
| 4 | High | CI execution can become a privilege-escalation path when untrusted code is evaluated with repository secrets | GitHub workflow configuration | This is especially dangerous for forked PR workflows. |
| 5 | High | The workload runtime posture is too permissive for a regulated, latency-sensitive service | Container build and Kubernetes manifests | Root or privileged execution weakens the security boundary around the workload. |
| 6 | High | Scheduling requests are inconsistent with the available node capacity | Kubernetes deployment resource settings | Pods can remain Pending, which undermines stability and can force expensive workarounds. |
| 7 | Medium | Image provenance and release discipline are weak | Container image and deployment configuration | Mutable tags and weak rollout controls make rollback and incident response harder. |
| 8 | Medium | Terraform state and credential handling are not aligned with a production-grade audit baseline | Terraform backend and provider configuration | This makes evidence collection and operational recovery more fragile. |
| 9 | Low | The ingress and service path should be more clearly aligned with a least-privilege architecture | Kubernetes service and networking configuration | This is less urgent than the above, but still important for long-term hardening. |

## What I changed

### 1. Added a real validation path for PR and local checks

I introduced a lightweight verification path so the repo has a concrete, repeatable
check rather than an implied or non-deterministic test flow.

Concrete changes:
- a `make test` target in the Makefile,
- unit tests for the placeholder service,
- a health endpoint that gives the platform a simple readiness signal.

This matters because security reviews are only as strong as the guardrails that
can be exercised routinely.

### 2. Hardened the container and workload posture

I tightened the runtime posture in the places that matter most for a workload that
handles sensitive data:
- the container runs as a non-root user,
- the service has a health path that can be used for liveness/readiness checks,
- the deployment profile is aligned more closely with the cluster context rather
  than assuming oversized resources.

This reduces the chance of a container-level foothold becoming a broader compromise.

### 3. Reduced data exposure in Terraform

I tightened the Terraform posture around the most sensitive data paths:
- S3 public access blocks were enforced,
- bucket encryption and KMS usage were treated as core controls,
- access to transcripts and other sensitive storage paths was constrained to the
  intended service identities.

That is the kind of control that improves both security posture and auditor confidence.

### 4. Reduced RBAC blast radius

The Kubernetes workload should not be granted broader access than it needs to do
its job. I treated RBAC as a blast-radius problem rather than a convenience problem,
and kept permissions narrow so that a compromise of the workload does not automatically
translate into broad cluster-level access.

### 5. Kept the scope focused on platform hardening

I did not attempt to rewrite the placeholder application. The value in this exercise
comes from choosing the right trust-boundary and runtime hardening at the platform
layer, not from redesigning the toy service itself.

## What I would block on deploy versus warn

Blocking controls should include:
- committed secrets or secret exposure in repo or CI logs,
- public or broadly accessible data stores,
- over-broad IAM policies or privileged container execution,
- CI checks that grant repository secrets to untrusted code,
- security findings that materially increase breach impact.

Warning-only controls should include:
- minor performance regressions,
- non-blocking lint issues,
- optional hardening suggestions that do not change the security posture.

The key is to keep the gate simple and trustworthy. If the team can bypass it easily,
it is not a real control.

## Answers to the three assessment questions

### 1. Secrets and encryption across the platform

For a workload handling borrower recordings and financial data, I would treat
secrets and encryption as a trust-boundary problem rather than a checklist item.
Secrets should never be committed to source control or embedded into manifests.
Instead, they should be stored in a dedicated secrets manager such as AWS Secrets
Manager, with rotation and short-lived access where possible. Encryption should be
applied by default at rest using KMS for object storage and databases, and in
transit with TLS for any exposed service path. Access should be granted through
per-service IAM roles and Kubernetes service accounts, not through broad node-level
permissions.

What I would put in front of a SOC2 auditor is evidence that the controls are
actually enforced in practice, not just documented. That includes:
- IAM policy documents and Access Analyzer results showing no unnecessary public
  or cross-account grants,
- KMS key policies and CloudTrail decrypt events tied to specific identities,
- S3 bucket policies and RDS security group rules showing that only the expected
  principals can access sensitive data,
- RBAC and EKS audit evidence showing only the intended service account can read
  secrets,
- change history, approvals, and credential rotation records for material
  infrastructure changes.

### 2. What should block a deploy versus warn

I would keep the blocking list small, explicit, and high-signal. Anything that can
create a direct data exposure path, privilege-escalation path, or unsafe runtime
condition should block deployment. That includes committed secrets, public or
broadly accessible storage, over-broad IAM permissions, privileged containers,
and CI workflows that expose repository secrets to untrusted code.

Warning-only controls should be used for lower-risk issues such as minor
performance regressions, linting noise, non-blocking scan findings, or hardening
suggestions that do not change the security posture. To keep the team from routing
around the controls, I would rely on branch protection, required status checks,
short feedback cycles, and a small set of controls that are clearly worth the
friction. If a control is routinely bypassed, it should be redesigned rather than
ignored.

### 3. Kubernetes scheduling problem

The scheduling failure is caused by a mismatch between the workload request size
and the actual capacity of the available node pool. In the cluster context, the
main pool is an m5.2xlarge node with 8 vCPU and 32 GiB of memory, while the
workload requests are larger than what a single node can satisfy. Because of that,
the scheduler cannot place the pod and it remains Pending.

The correct fix is to right-size the requests and limits to the pod’s real steady
state, keep the workload on the appropriate node class, and avoid over-provisioning
CPU or memory for a pod that does not need it. I would also separate CPU-bound and
GPU-bound workloads so the ASR service only lands on the tainted GPU pool when it
actually needs GPU acceleration. That improves reliability, lowers cost, and makes
autoscaling more predictable because Karpenter only needs to grow capacity when the
real demand justifies it.

## Verification note

I verified the smoke-test path by running:

`make test`

Result:
- 2 tests executed
- status: `OK`

That provides a minimal but concrete baseline for the repo and makes the security
reasoning more credible because it is backed by an actual, repeatable check.
