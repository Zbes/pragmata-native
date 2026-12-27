#!/usr/bin/env bash
# Same SDK as the validator in the installed packer. Pin both checkouts.
set -euo pipefail
fetch() {
    local name=$1 commit=$2 path=$3
    if [[ ! -d "$path" ]]; then
        git clone -q --depth 1 --branch vulkan-sdk-1.4.363.0 "https://github.com/KhronosGroup/$name.git" "$path"
    fi
    if [[ -d "$path/.git" ]]; then
        test "$(git -C "$path" rev-parse HEAD)" = "$commit"
        git -C "$path" diff --exit-code HEAD --
    else
        test "$(cat "$path/.prg-commit")" = "$commit"
    fi
    printf '%s\n' "$commit" > "$path/.prg-commit"
}
dst=runtime/prg-deps/spirv-tools
fetch SPIRV-Tools ef96ed763b43b59b33b31b362f09a02b729fa1c9 "$dst"
fetch SPIRV-Headers 496543121ce6419f23d6fa5d7194ba66c36212d2 "$dst/external/spirv-headers"
