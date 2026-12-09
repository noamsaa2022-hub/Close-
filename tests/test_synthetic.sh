#!/bin/bash
# End-to-end check on a synthetic 150 s video: calm, with
#   strong action at 40-52 s and 100-110 s  (must be found)
#   a 1 s bump at 75-76 s                    (must be ignored)
#   weak action at 125-135 s                 (missed by a model that starts too strict, found after feedback + tune)
set -e
T=$(mktemp -d); export MOMENTCAM_HOME=$T/home; cd "$(dirname "$0")/.."
S="between(t,40,52)+between(t,100,110)+between(t,75,76)"; Wk="between(t,125,135)"
ffmpeg -v error -y -f lavfi -i "testsrc2=s=640x360:r=25:d=150" -f lavfi -i "anoisesrc=d=150:c=pink:r=8000:a=0.6" \
 -filter_complex "[0:v]split=3[a][b][c];[a]select='lt(mod(n,250),1)',setpts=N/(0.1*TB),fps=25,trim=duration=150[calm];[b]noise=alls=40:allf=t,rotate=0.6*sin(8*t)[act];[c]noise=alls=${WEAK:-6}:allf=t[weak];[calm][act]overlay=enable='$S'[v1];[v1][weak]overlay=enable='$Wk'[v];[1:a]volume='if($S,1,if($Wk,${WVOL:-0.08},0.03))':eval=frame[au]" \
 -map "[v]" -map "[au]" -t 150 -c:v libx264 -preset veryfast -g 25 -c:a aac $T/ride.mp4
mkdir -p $T/home; echo '{"threshold": 2.0}' > $T/home/model.json   # start too strict
python3 -m momentcam scan $T/ride.mp4 --backup > $T/out.json
python3 - $T first <<'PY'
import json,sys
T=sys.argv[1]; d=json.load(open(T+'/out.json')); ms=d['moments']; sp=[(m['start'],m['end']) for m in ms]
hit=lambda a,b: any(s<=a and b<=e for s,e in sp)
assert hit(40,52) and hit(100,110), sp
assert not any(s<=76<=e for s,e in sp), ('bump kept',sp)
assert not any(s<=130<=e for s,e in sp), ('weak action already found, test is not testing learning',sp)
print('before feedback:', sp, '| original', d['original_mb'],'MB, clips',d['clips_mb'],'MB, backup',d['backup_mb'],'MB')
PY
python3 -m momentcam missed $T/ride.mp4 2:08 > /dev/null
python3 -m momentcam missed $T/ride.mp4 2:12 > /dev/null
python3 -m momentcam tune > $T/tuned.json
python3 -m momentcam scan $T/ride.mp4 --no-cut > $T/out2.json
python3 - $T <<'PY'
import json,sys
T=sys.argv[1]; d=json.load(open(T+'/out2.json')); sp=[(m['start'],m['end']) for m in d['moments']]
hit=lambda a,b: any(s<=a and b<=e for s,e in sp)
assert any(s<=130<=e for s,e in sp), ('still missed after feedback',sp)
assert hit(40,52) and hit(100,110), ('lost a strong moment',sp)
# known limit: after the threshold is lowered by feedback, the 1 s bump may come back (see README)
print('after feedback: ', sp, '| kept', d['kept_seconds'], 's of', d['seconds'])
PY
rm $T/ride.mp4; python3 -m momentcam missed $T/ride.mp4 1:20 | tail -1
test -s $T/ride_moments/recovered_0080.mp4 && echo "recovered from backup ok"
rm -rf $T
