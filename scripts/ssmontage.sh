#!/usr/bin/env bash
# Combine screenshots into one image with ImageMagick's montage.
CROP_ARG="1440x2672+0+0"
GEOMETRY_ARG="x1000+2+2"
OUTPUT_FILE="ssmontage.png"

function help {
cat <<HELP
    Usage: $0 [OPTIONS]... [FILE]...

    Creates a montage of FILEs (default: screenshots/*.png) with ImageMagick.

    -crop WxH+X+Y          Crop every image first.     Default: $CROP_ARG
    -geometry GEOMETRY     Tile size and spacing.      Default: $GEOMETRY_ARG
    -o | -output FILE      Output image.               Default: $OUTPUT_FILE
    -h | --help            Display this text
HELP
}

FILES=()

# need_value OPTION ARGC: the option needs a value
need_value() {
    if (( $2 < 2 )); then
        echo "Error: $1 needs a value" >&2
        exit 1
    fi
}

while (( "$#" )); do
    case "$1" in
    -crop)
        need_value "$1" $#
        CROP_ARG=$2
        shift 2
    ;;
    -geometry)
        need_value "$1" $#
        GEOMETRY_ARG=$2
        shift 2
    ;;
    -o|-output)
        need_value "$1" $#
        OUTPUT_FILE=$2
        shift 2
    ;;
    -h|-help|--help)
        help
        exit 0
    ;;
    --) # end argument parsing
        shift
        FILES+=("$@")
        break
    ;;
    -*) # unsupported flags
        echo "Error: Unsupported flag $1" >&2
        help
        exit 1
    ;;
    *) # file names (kept intact, spaces included)
        FILES+=("$1")
        shift
    ;;
    esac
done

if (( ${#FILES[@]} == 0 )); then
    shopt -s nullglob
    FILES=(screenshots/*.png)
    if (( ${#FILES[@]} == 0 )); then
        echo "Error: no files given and no screenshots/*.png" >&2
        exit 1
    fi
fi

# ImageMagick 7 installs `magick` (montage may be missing); 6 installs `montage`
if command -v magick >/dev/null; then
    MONTAGE=(magick montage)
elif command -v montage >/dev/null; then
    MONTAGE=(montage)
else
    echo "Error: ImageMagick is not installed (montage/magick not found)" >&2
    exit 1
fi

"${MONTAGE[@]}" -crop "$CROP_ARG" -geometry "$GEOMETRY_ARG" "${FILES[@]}" "$OUTPUT_FILE" &&
    echo "Wrote $OUTPUT_FILE (${#FILES[@]} images)"
