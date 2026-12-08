#!/bin/bash
# End-to-end check on a synthetic 150 s video: calm, with action at 40-52 s and 100-110 s.
set -e
T=$(mktemp -d); export MOMENTCAM_HOME=$T/home; cd "$(dirname "$0")/.."
ffmpeg -v error -y -f lavfi -i "testsrc2=s=640x360:r=25:d=150" -f lavfi -i "anoisesrc=d=150:c=pink:r=8000:a=0.6" \
 -filter_complex "[0:v]split[a][b];[a]select='lt(mod(n,250),1)',setpts=N/(0.1*TB),fps=25,trim=duration=150[calm];[b]noise=alls=40:allf=t,rotate=0.6*sin(8*t)[act];[calm][act]overlay=enable='between(t,40,52)+between(t,100,110)'[v];[1:a]volume='if(between(t,40,52)+between(t,100,110),1,0.03)':eval=frame[au]" \
 -map "[v]" -map "[au]" -t 150 -c:v libx264 -preset veryfast -g 25 -c:a aac $T/ride.mp4
python3 -m momentcam scan $T/ride.mp4 --discard > $T/out.json
python3 - $T <<'PY'
import json,sys,os
T=sys.argv[1]; d=json.load(open(T+'/out.json')); ms=d['moments']
assert len(ms)==2, ms
assert ms[0]['start']<=40<=52<=ms[0]['end'] and ms[1]['start']<=100<=110<=ms[1]['end'], ms
assert d['original_deleted'] and not os.path.exists(T+'/ride.mp4')
print('moments ok', [(m['start'],m['end']) for m in ms], '| original', d['original_mb'],'MB -> clips',d['clips_mb'],'MB + backup',d['backup_mb'],'MB')
PY
python3 -m momentcam missed $T/ride.mp4 1:15
test -s $T/ride_moments/recovered_0075.mp4 && echo "recovered from backup ok"
python3 -m momentcam tune > /dev/null && echo "tune ok"
rm -rf $T
