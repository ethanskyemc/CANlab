# CANlab release policy
Use this repository as the working source. Preserve local changes. The repository is public, so keep personal data and secrets out of it.
For every release, update version strings and release notes. Run the test suite and build and test the relevant application or firmware. Document remaining hardware limitations.
Stage only reviewed project changes. Exclude personal captures, device settings, secrets and build caches.
Use tools/release.sh with a new vX.Y.Z (app) or cayenne-vX.Y.Z (firmware) tag and the release archives. The script commits staged changes and pushes the tag and main together. Verify the remote commit, release and assets before reporting success. Never overwrite a published tag. If the tool is unavailable, perform the equivalent steps using Git and GitHub.
