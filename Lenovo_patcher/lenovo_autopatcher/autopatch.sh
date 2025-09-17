#! /bin/bash

executable="$(dirname "$(realpath $0)")/patch/autopatch.py"

python "$executable" "$@"