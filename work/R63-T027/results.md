# Verification Results — R63-T027 (`rectangles`)

## Tool Versions
- `go version go1.27.4 darwin/arm64`
- `Python 3.14.7`

## Exercise Test Runs
- Expected enabled cases (`.meta/tests.toml`): `14`
- Learner stub (`rectangles.go`): `rc=1` (unsolved=True)
- Reference (`.meta/example.go`): `rc=0`, `passed=14`, `failed=0`

## Micro-Examples
- `ascii_byte_indexing`: `rc=0`, expected=`bytes=3 col1='-' isPlus=true`, actual=`bytes=3 col1='-' isPlus=true`
- `utf8_multibyte_pitfall`: `rc=0`, expected=`bytes=5 runes=3 col1_byte=0xe2`, actual=`bytes=5 runes=3 col1_byte=0xe2`

**All assertions passed:** `True`
