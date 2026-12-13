# Isolated verification

## Local Docker

From a trusted Agent Ready checkout, build the sample Linux image. It contains Python, Git, Gitleaks, actionlint and ShellCheck. Add the target project's pinned compilers, dependencies and offline caches in an independently reviewed image. Keep secrets out of the image, build context and repository history.

```sh
docker build -t agent-ready:local ci
```

From the clean target Git root, use the external installation. Either supply a trusted base or use the local approval.

```sh
agent-ready sandbox --image agent-ready:local --base "$APPROVED_SHA"
agent-ready sandbox --image agent-ready:local --acceptance "$HOME/owner-tests/shipping.py"
agent-ready sandbox --image agent-ready:local --timeout 120 -- python3 -B -m unittest
```

The first two commands run the trusted gate. The third runs a disposable command and conveys no approval. To try an offline agent, include its executable and model in the trusted image and pass the command after `--`. It cannot contact a cloud model. Only stdout, stderr and the exit status are returned. The container's files and local report disappear on exit. To keep proposed edits, have the disposable command print a patch to stdout for independent inspection. Never apply unchecked output automatically.

The launcher exports committed HEAD and reachable history as a [Git bundle](https://git-scm.com/docs/git-bundle). It mounts that bundle, the trusted gate and any owner test read-only. Docker runs as UID 65532 with a read-only root, temporary writable storage, no external networking, no added capabilities and no Docker socket or host checkout. The default limits are two CPUs, 2 GiB of memory, 256 processes, a 1 GiB temporary filesystem and 15 minutes. See the [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/). Preload the image and ensure the mounted scripts are readable by the container user. There is no automatic host fallback.

This limits writes and network access for a launched task. It cannot restrict the agent that launches Docker on the host. The project code and check processes share a container and can see committed history and any mounted test. Local results can be forged by hostile code. Keep high-risk work on disposable workers, protect the host and credentials separately, and review logs as untrusted text. Native macOS jobs, network services, submodule contents and Git LFS blobs require additional provisioning.

## Independent GitHub Actions

This optional path requires an organization or enterprise with [ruleset workflows](https://docs.github.com/en/enterprise-cloud@latest/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-workflows-to-pass-before-merging). It is separate from `github-rules`, which requires named project checks.

1. Review a complete setup on the target's default branch. Keep the tool source, the required workflow and its approval permissions outside the target agent's control.
2. Make a trusted tool commit and an image with all offline dependencies available to GitHub-hosted runners. The supplied workflow expects a publicly readable CLI repository and public image. Pin the full Git commit and image digest. Use a public image only for material approved for publication.
3. In a separate administration repository, render the workflow with the trusted CLI. Review it before committing it.

```sh
agent-ready required-workflow --repository "$TOOL_OWNER_AND_REPO" \
  --commit "$TOOL_COMMIT" --image "$IMAGE_WITH_SHA256_DIGEST" \
  > .github/workflows/agent-ready-required.yml
```

4. In organization rulesets, select the administration repository's workflow as required for the target branches. Restrict bypass rights. Test a passing proposal, a deliberately broken one and an attempt to edit the project's own workflow. Confirm the external job and exact merge SHA on GitHub before declaring enforcement active.

The template responds to pull requests and merge groups, gives the token read-only contents access, disables persisted checkout credentials and checks the event's base against the proposed merge. It runs project checks only inside Docker. It has no self-approval option. Protected changes need a separate administrator-controlled maintenance process. If the image or a platform is missing, verification fails. The launcher does not change GitHub settings, push an image or install a required workflow.
