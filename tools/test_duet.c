// Check snapshot ownership at the three supported scene sizes, including
// aliasing of window serials and missing or ambiguous captures.
#include <assert.h>
#include <stdio.h>
#include "vka_duet.h"

int main(void) {
    unsigned inputs[][2]={{640,360},{992,558},{1280,720}};
    assert(!prg_duet_geometry(992,558,1920,1080));
    assert(!prg_duet_geometry(1280,558,1280,720));
    for(int i=0;i<3;i++){
        duet_map d={0};
        duet_size size={DUET_GSR2,inputs[i][0],inputs[i][1],1280,720};
        assert(prg_duet_geometry(size.rw,size.rh,size.ow,size.oh));
        duet_prepare(&d,7,100,0,size);
        duet_capture(&d,7,1); duet_window(&d,44,7);
        vka_duet a=duet_take(&d,44);
        assert(a.mv==1 && a.frame==7 && a.seq==100);
        duet_prepare(&d,8,101,0,size);
        duet_capture(&d,8,2); duet_window(&d,45,8);
        vka_duet b=duet_take(&d,45);
        assert(duet_contiguous(a,70,b,71));
        assert(!duet_contiguous(a,70,b,72));
        b.size.rw++;
        assert(!duet_contiguous(a,70,b,71));
        duet_prepare(&d,9,102,0,size);
        duet_capture(&d,8,3); duet_window(&d,44,9);
        assert(!duet_take(&d,44).mv);
        duet_prepare(&d,10,103,0,size);
        duet_capture(&d,10,4); duet_window(&d,44,10);
        assert(!duet_take(&d,47).mv);
        duet_prepare(&d,11,104,0,size);
        duet_capture(&d,11,5); duet_capture(&d,11,6); duet_window(&d,44,11);
        assert(!duet_take(&d,44).mv);
    }
    puts("PASS: GSR2 360/558/720 pair checks, no stale, dropped or ambiguous vectors");
    return 0;
}
