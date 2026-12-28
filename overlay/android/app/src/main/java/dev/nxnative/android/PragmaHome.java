package dev.nxnative.android;

import android.app.ActivityManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.Build;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.util.ArrayList;
import java.util.Locale;
import java.util.function.IntConsumer;
import java.util.function.Supplier;

/** A single-title panel. The original file picker, preparation jobs, save and launch
 * checks stay in MainActivity. All graphics rows write the host's per-title settings. */
final class PragmaHome extends LinearLayout {
    private static final int W = LayoutParams.WRAP_CONTENT, M = LayoutParams.MATCH_PARENT;
    private static final int WHITE = 0xfff3fbff, ICE = 0xff94ddff, MUTED = 0xffbad1df;
    private final MainActivity a;
    private final boolean ko, narrow, low;
    private final Game game;
    private final boolean preparing;
    private final ArrayList<TextView> tabs = new ArrayList<>();
    private final ArrayList<Runnable> refreshers = new ArrayList<>();
    private final ArrayList<View> rows = new ArrayList<>();
    private LinearLayout list;
    private ScrollView scroll;
    private TextView help, heading, status, jobText;
    private ProgressBar progress;
    private View selected;
    private Ui.Action start;
    private int tab;

    static SharedPreferences local(Context c) { return c.getSharedPreferences("pragmata_launch", Context.MODE_PRIVATE); }
    static boolean quick(Context c) { return local(c).getBoolean("quick", false); }
    static void setup(MainActivity a) {
        PragmaProfile.init(a);
        if (!local(a).getBoolean("languageChosen", false)) {
            local(a).edit().putBoolean("languageChosen", true).commit();
            if (Languages.picked(a) == null) Languages.apply(a, Languages.find(Locale.KOREAN));
        }
    }

    // Only a successful, explicit launch arms the next cold start. Leave a window
    // to recover to Home if the game process exits during early initialization.
    static boolean allowQuick(MainActivity a) {
        long since = System.currentTimeMillis() - local(a).getLong("launchAt", 0);
        return quick(a) && (since >= 90000 || since < 0);
    }
    static void starting(Context c) { local(c).edit().putLong("launchAt", System.currentTimeMillis()).commit(); }
    static void returned(Context c) { local(c).edit().remove("launchAt").apply(); }
    private int d(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private String l(String k, String e) { return ko ? k : e; }
    private LinearLayout box(boolean vertical) {
        LinearLayout v = new LinearLayout(a);
        v.setOrientation(vertical ? VERTICAL : HORIZONTAL);
        v.setGravity(vertical ? Gravity.START : Gravity.CENTER_VERTICAL);
        return v;
    }
    private TextView word(String s, float size, int color, boolean bold) {
        TextView t = new TextView(a);
        t.setText(s); t.setTextColor(color); t.setTextSize(size);
        t.setTypeface(Typeface.create(bold ? "sans-serif-medium" : "sans-serif", Typeface.NORMAL));
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setIncludeFontPadding(false);
        t.setShadowLayer(d(2), 0, 1, 0xaa001024);
        return t;
    }
    private void line(LinearLayout root, boolean upright) {
        View rule = new View(a);
        rule.setBackgroundColor(0x607cc4e6);
        root.addView(rule, new LayoutParams(upright ? 1 : M, upright ? M : 1));
    }
    private GradientDrawable glow(int from, int to) {
        return new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[]{from,to});
    }
    private Drawable button(boolean active, boolean main) {
        StateListDrawable b = new StateListDrawable();
        b.addState(new int[]{android.R.attr.state_pressed}, glow(0xff117acb,0xff43b5ee));
        GradientDrawable focus = glow(0xff1653ab,0xff057ad4);
        focus.setStroke(d(1),0xffa5eaff);
        b.addState(new int[]{android.R.attr.state_focused}, focus);
        b.addState(new int[0], main ? glow(0xff1152ba,0xff007ac6) : active ?
                glow(0xd0124388,0x902562a0) : new ColorDrawable(Color.TRANSPARENT));
        return b;
    }
    private void press(View b, Runnable go) {
        b.setFocusable(true); b.setClickable(true);
        b.setDefaultFocusHighlightEnabled(false);
        b.setOnClickListener(v -> go.run());
    }
    private LayoutParams weighted(float weight) { return new LayoutParams(0,M,weight); }
    private TextView label(String s, int width) {
        TextView v=word(s, low?13:15, WHITE,true);
        v.setGravity(Gravity.CENTER); v.setPadding(d(8),0,d(8),0);
        v.setMinWidth(d(width)); v.setSingleLine();
        v.setEllipsize(TextUtils.TruncateAt.END);
        return v;
    }
    PragmaHome(MainActivity a, Game game, int category) {
        super(a); this.a=a; this.game=game;
        ko="ko".equals(getResources().getConfiguration().getLocales().get(0).getLanguage());
        int wd = getResources().getConfiguration().screenWidthDp;
        narrow = wd < 650 || getResources().getConfiguration().orientation == android.content.res.Configuration.ORIENTATION_PORTRAIT;
        low = getResources().getConfiguration().screenHeightDp < 455;
        preparing = Ondevice.showing();
        setOrientation(VERTICAL);
        setLayoutDirection(LAYOUT_DIRECTION_LTR);
        // On Android 13 and 14 a decor-fitting window consumes the insets
        // before they reach this panel. Apply the same edge layout on all APIs.
        a.getWindow().setDecorFitsSystemWindows(false);
        int margin=d(narrow?14:low?21:36);
        setPadding(margin,d(10),margin,d(12));
        setOnApplyWindowInsetsListener((v,in) -> {
            Insets m=in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            int x=d(narrow?14:low?21:36);
            setPadding(x+m.left,m.top+d(low?2:10),x+m.right,m.bottom+d(low?4:12));
            return in;
        });
        LinearLayout head=box(false);
        TextView title=word(l("옵션","Options"),low?23:29,WHITE,true);
        head.addView(title,new LayoutParams(W,M));
        TextView brand=word("PRAGMATA",narrow?12:17,WHITE,true);
        brand.setLetterSpacing(.31f);
        brand.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
        head.addView(brand,weighted(1));
        TextView ver=word("   /   v"+BuildConfig.VERSION_NAME,12,ICE,false);
        head.addView(ver);
        addView(head,new LayoutParams(M,d(low?47:70)));
        line(this,false);
        LinearLayout area=box(narrow);
        LayoutParams ap=new LayoutParams(M,0,1);
        ap.topMargin=ap.bottomMargin=d(low?6:18);
        addView(area,ap);

        LinearLayout nav=box(!narrow);
        if(narrow) {
            HorizontalScrollView bar=new HorizontalScrollView(a);
            bar.setHorizontalScrollBarEnabled(false); bar.setFillViewport(true);
            bar.addView(nav,new FrameLayout.LayoutParams(W,M));
            area.addView(bar,new LayoutParams(M,d(46)));
            line(area,false);
        } else {
            ScrollView bar=new ScrollView(a);
            bar.addView(nav); bar.setVerticalScrollBarEnabled(false);
            area.addView(bar,weighted(.91f));
            line(area,true);
        }
        String[] names = ko ? new String[]{"그래픽","세부 조정","조작·언어","데이터","시스템"} :
                                new String[]{"Graphics","Detail","Input & language","Data","System"};
        for (int i=0;i<names.length;i++) {
            int index=i;
            TextView b=label(names[i],narrow?72:0);
            if(!narrow) { b.setGravity(Gravity.CENTER_VERTICAL); b.setPadding(d(low?9:15),0,d(4),0); }
            press(b,()->show(index)); tabs.add(b);
            LayoutParams lp=narrow?new LayoutParams(W,M,1):new LayoutParams(M,d(low?38:48));
            if(!narrow) lp.setMarginEnd(d(9));
            nav.addView(b,lp);
        }
        list=box(true);
        scroll=new ScrollView(a);
        scroll.setVerticalScrollBarEnabled(true);
        scroll.setScrollBarStyle(View.SCROLLBARS_OUTSIDE_INSET);
        scroll.addView(list);
        if(!narrow) scroll.setPadding(d(9),0,d(9),0);
        area.addView(scroll,narrow?new LayoutParams(M,0,1):weighted(2.48f));
        line(area,!narrow);
        LinearLayout info=box(true);
        info.setPadding(d(narrow?5:low?12:21),d(low?4:10),d(4),d(4));
        heading=word("",low?14:16,ICE,true);
        info.addView(heading);
        help=word("",low?12:14,WHITE,false);
        help.setLineSpacing(0,1.28f);
        help.setPadding(0,d(7),0,0);
        if(narrow) {help.setMaxLines(low ? 1 : 3);help.setEllipsize(TextUtils.TruncateAt.END);}
        if(narrow) info.addView(help);
        else {
            ScrollView detail=new ScrollView(a);
            detail.addView(help); info.addView(detail,new LayoutParams(M,0,1));
            ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();
            a.getSystemService(ActivityManager.class).getMemoryInfo(m);
            if(!low) {
                TextView chip=word(Build.SOC_MODEL+"    /    Android "+Build.VERSION.RELEASE,12,ICE,true);
                chip.setPadding(0,0,0,d(8)); info.addView(chip);
            }
            LinearLayout ram=box(false);
            ram.addView(word(l("시스템 메모리","Memory"),low?11:13,MUTED,false),weighted(1));
            double unit=1073741824.0;
            ram.addView(word(String.format(Locale.ROOT,"%.1f / %.1f GB",(m.totalMem-m.availMem)/unit,m.totalMem/unit),low?11:13,WHITE,true));
            info.addView(ram,new LayoutParams(M,d(22)));
            ProgressBar gauge=meter();
            gauge.setProgress((int)((m.totalMem-m.availMem)*1000/Math.max(1,m.totalMem)));
            info.addView(gauge,new LayoutParams(M,d(8)));
        }
        area.addView(info,narrow?new LayoutParams(M,W):weighted(1.42f));
        bottom();
        refreshProgress();
        show(Math.max(0,Math.min(names.length-1,category)));
        post(()->{ requestApplyInsets(); if (!isInTouchMode() && !rows.isEmpty()) rows.get(0).requestFocus(); });
    }

    private ProgressBar meter() {
        ProgressBar p=new ProgressBar(a,null,android.R.attr.progressBarStyleHorizontal);
        p.setMax(1000); p.setProgressTintList(android.content.res.ColorStateList.valueOf(ICE)); return p;
    }
    private void bottom() {
        line(this,false);
        LinearLayout foot=box(false);
        foot.setPadding(0,d(low?5:10),0,0);
        LinearLayout meta=box(true);
        meta.setGravity(Gravity.CENTER_VERTICAL);
        status=Ui.status(a,"",R.color.bn_text_2);
        status.setTextSize(12);
        status.setMaxLines(1);
        status.setEllipsize(TextUtils.TruncateAt.END);
        if (preparing) {
            jobText=word("",narrow?12:13,WHITE,false); jobText.setMaxLines(narrow ? 2 : 1);
            jobText.setEllipsize(TextUtils.TruncateAt.END); meta.addView(jobText);
            progress=meter();meta.addView(progress,new LayoutParams(M,d(8)));
            press(meta,()->Ondevice.sheet(a));
        } else if (game!=null) {
            meta.addView(status); status.setText(l("게임 확인 중","Checking game"));
        } else {
            TextView empty=word(narrow?".NUP   /   .NSP":l("처음에는 보유한 게임 파일을 선택하세요.","Choose your game file to get started."),narrow?12:14,MUTED,false);
            empty.setMaxLines(2); meta.addView(empty);
        }
        foot.addView(meta,weighted(1));
        start=Ui.action(a,preparing?R.drawable.ic_build:game==null?R.drawable.ic_add:R.drawable.ic_play,
                preparing?l("준비 상태","Preparation"):game==null?l("게임 파일 선택","Choose game file"):l("게임 시작","Start game"),
                Ui.Kind.PRIMARY,v->{ if(Ondevice.showing()) Ondevice.sheet(a); else if(game==null)a.pickNupHere();else a.launch(game); });
        start.setMinimumHeight(0);
        start.setBackground(button(true,true));
        start.label.setTextColor(WHITE); start.label.setTextSize(low?14:16);
        start.icon.setImageTintList(android.content.res.ColorStateList.valueOf(WHITE));
        start.setPadding(d(8),0,d(8),0);
        start.label.setEllipsize(TextUtils.TruncateAt.END);
        LayoutParams lp = new LayoutParams(d(narrow?168:low?180:227),d(low?42:52));
        lp.setMarginStart(d(8));
        foot.addView(start,lp);
        addView(foot,new LayoutParams(M,W));
        if (game!=null && !preparing) a.checkHome(game,status,start,meta);
    }
    // Driven by the existing preparation panel. No second polling loop while the app is hidden.
    void refreshProgress() {
        if(!preparing || !Ondevice.showing()) return;
        float p = Ondevice.progress();
        String label = (p >= 0 ? Math.round(100*p) + "%   " : "") + Ondevice.progressLine();
        if (!TextUtils.equals(jobText.getText(), label)) jobText.setText(label);
        progress.setIndeterminate(p < 0);
        if (p >= 0) progress.setProgress(Math.round(1000*p));
    }

    private static final class SwitchTrack extends Drawable {
        private final boolean on;
        private final Paint ink = new Paint(Paint.ANTI_ALIAS_FLAG);
        SwitchTrack(boolean on){this.on=on;}
        @Override public void draw(Canvas c) {
            Rect b=getBounds(); float r=b.height()*.5f;
            RectF f=new RectF(b);f.inset(1,1);
            ink.setStyle(Paint.Style.FILL);ink.setColor(on?0xff1478db:0xb003101c);c.drawRoundRect(f,r,r,ink);
            ink.setColor(on?0xff8edefe:0xffc7e2fb);ink.setStyle(Paint.Style.STROKE);ink.setStrokeWidth(1.4f);
            c.drawRoundRect(f,r,r,ink);ink.setStyle(Paint.Style.FILL);ink.setColor(WHITE);
            c.drawCircle(on?b.right-r:b.left+r,b.exactCenterY(),r*.66f,ink);
        }
        @Override public void setAlpha(int a){ink.setAlpha(a);}
        @Override public void setColorFilter(ColorFilter f){ink.setColorFilter(f);}
        @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
    }
    private static final class Strip extends Drawable {
        final Paint paint = new Paint();
        final Path cut = new Path();
        @Override public void draw(Canvas c) {
            Rect b=getBounds(); int w=b.width(), h=b.height();
            paint.setShader(new LinearGradient(0,0,w,0,0xe41e5499,0xec006ecb,Shader.TileMode.CLAMP));
            c.drawRect(b,paint); paint.setShader(null); paint.setColor(0x25d1f6ff);
            for(int y=2;y<h;y+=5) for(int x=4;x<w/3;x+=6)c.drawPoint(x,y,paint);
            paint.setColor(0xff95ebff); c.drawRect(0,0,3,h,paint);
            cut.rewind(); cut.moveTo(w-10,0); cut.lineTo(w,0);cut.lineTo(w,10);cut.close();c.drawPath(cut,paint);
        }
        @Override public void setAlpha(int a) { paint.setAlpha(a); }
        @Override public void setColorFilter(ColorFilter cf) { paint.setColorFilter(cf); }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }
    private void select(View row,String title,String description) {
        if(selected!=row) {
            if(selected!=null) selected.setBackground(null);
            selected=row; row.setBackground(new Strip());
        }
        heading.setText(title);
        help.setText(description);
        if(help.getParent() instanceof ScrollView)((ScrollView)help.getParent()).scrollTo(0,0);
    }
    private void row(String title,String desc,Supplier<String> value,IntConsumer change,boolean action) {
        LinearLayout r=box(false); r.setPadding(d(7),0,d(4),0);
        TextView name=word(title,low||narrow?14:16,WHITE,false);
        name.setMaxLines(2); name.setEllipsize(TextUtils.TruncateAt.END);
        r.addView(name,weighted(1));
        TextView left=word("‹",24,ICE,true), right=word("›",24,ICE,true);
        left.setGravity(Gravity.CENTER);right.setGravity(Gravity.CENTER);
        if(!action)r.addView(left,new LayoutParams(d(narrow?21:28),M));
        TextView current=word("",low||narrow?13:15,WHITE,true);
        current.setGravity(action?Gravity.END|Gravity.CENTER_VERTICAL:Gravity.CENTER);
        current.setMaxLines(2);current.setEllipsize(TextUtils.TruncateAt.END);
        if(value!=null)r.addView(current,new LayoutParams(d(narrow?99:low?104:142),M));
        r.addView(right,new LayoutParams(d(narrow?21:28),M));
        Runnable describe=()->select(r,title,desc);
        Runnable fresh=()->{
            if(value==null)return;
            String s=value.get();
            current.setText(s);
            if(s.equals(l("켜기","On")) || s.equals(l("끄기","Off"))) {
                SwitchTrack track=new SwitchTrack(s.equals(l("켜기","On")));
                track.setBounds(0,0,d(32),d(17));
                current.setCompoundDrawablePadding(d(6));
                current.setCompoundDrawables(track,null,null,null);
                current.setPadding(d(narrow?6:low?8:22),0,d(5),0);
            }
        };
        refreshers.add(fresh);fresh.run();
        IntConsumer step=delta->{describe.run();change.accept(delta);refreshValues();};
        press(r,()->step.accept(1));
        if(!action){
            left.setOnClickListener(v->step.accept(-1));
            left.setFocusable(false); left.setContentDescription(l("이전 ","Previous ")+title);
            r.setOnKeyListener((v,k,e)->{
                if(k!=KeyEvent.KEYCODE_DPAD_LEFT && k!=KeyEvent.KEYCODE_DPAD_RIGHT)return false;
                if(e.getAction()==KeyEvent.ACTION_DOWN && e.getRepeatCount()==0) step.accept(k==KeyEvent.KEYCODE_DPAD_LEFT?-1:1);
                return true;
            });
        }
        r.setOnFocusChangeListener((v,f)->{if(f)describe.run();});
        list.addView(r,new LayoutParams(M,d(low?40:narrow?46:50)));
        rows.add(r);
        if(rows.size()==1)describe.run();
    }
    boolean owns(Ui.Action action) { return start == action; }
    void refreshValues(){ for(Runnable r:refreshers) r.run(); }
    private void link(String t,String desc,Runnable r){row(t,desc,null,n->r.run(),true);}
    private void toggle(String t,String desc,Supplier<Boolean> read,java.util.function.Consumer<Boolean> write){
        row(t,desc,()->read.get()?l("켜기","On"):l("끄기","Off"),n->write.accept(!read.get()),false);
    }
    private void choose(String t,String desc,String[] choices,java.util.function.IntSupplier get,IntConsumer set) {
        row(t,desc,()->choices[get.getAsInt()],n->set.accept(Math.floorMod(get.getAsInt()+n,choices.length)),false);
    }
    private void show(int i) {
        tab=i;a.homeCategory=i;
        for(int j=0;j<tabs.size();j++){
            TextView v=tabs.get(j);
            v.setBackground(button(j==i,false));v.setSelected(j==i);
            v.setTextColor(i==j?WHITE:MUTED);
        }
        selected=null; list.removeAllViews(); refreshers.clear();rows.clear();scroll.scrollTo(0,0);
        if(tab==0)graphics();
        else if(tab==1)detail();
        else if(tab==2) { controls(); languages(); }
        else if(tab==3)data();
        else system();
        if(!isInTouchMode() && !rows.isEmpty()) rows.get(0).requestFocus();
    }
    boolean keys(KeyEvent e) {
        int k=e.getKeyCode();
        if(k==KeyEvent.KEYCODE_BUTTON_START) {
            if(e.getAction()==KeyEvent.ACTION_UP && start.isEnabled())start.performClick();
            return true;
        }
        int step=PadFocus.tabStep(k);
        if(step==0)return false;
        if(e.getAction()==KeyEvent.ACTION_DOWN && e.getRepeatCount()==0)
            show(Math.floorMod(tab+step,tabs.size()));
        return true;
    }
    private void graphics() {
        String[] modes=ko?new String[]{"휴대 360p","독 540p"}:new String[]{"Handheld 360p","Docked 540p"};
        row(l("프리셋","Preset"),
                l("휴대는 360p, 기본값인 독은 540p로 그립니다. 두 모드 모두 GSR2 NEXT로 720p까지 복원하고 SGSR 1로 1080p까지 확대합니다. 상한은 30 FPS이며 VRS와 프레임 생성은 꺼집니다.",
                  "Handheld renders at 360p and Docked (default) at 540p. Both use GSR2 NEXT to reach 720p and SGSR 1 to reach 1080p. Both cap at 30 FPS and disable VRS and frame generation."),
                ()->{int i=PragmaProfile.preset(a);return i<0?l("사용자 설정","Custom"):modes[i];},
                n->{int i=PragmaProfile.preset(a);PragmaProfile.preset(a,Math.floorMod((i<0&&n<0?0:i)+n,modes.length));},false);
        choose(l("3D → 출력 해상도","3D → output"),
                l("360p는 640 × 360, 540p는 960 × 540입니다. 720p 입력도 직접 선택할 수 있습니다. 1080p 출력은 720p 게임 화면을 확대합니다. 지원하지 않는 게임 빌드는 기본 3D 크기를 유지합니다.",
                  "Source sizes are 640 × 360 and 960 × 540. You can also select 720p manually. For 1080p output the app scales the 720p game frame. Unrecognized builds keep the original input."),
                new String[]{"360p → 720p","432p → 864p","360p → 1080p","540p → 1080p","720p → 1080p"},
                ()->PragmaProfile.size(a),n->PragmaProfile.size(a,n));
        int[] rates={20,30,40,45,60};
        row(l("프레임 레이트","Frame rate"),l("게임 프레임의 상한입니다. 30 FPS를 유지하려면 한 프레임을 약 33.3ms 안에 처리해야 합니다.","Caps real frames. A steady 30 FPS needs a frame every 33.3 ms."),
                ()->PragmaProfile.fps(a)+" FPS",n->{int k=0;for(int i=0;i<rates.length;i++)if(rates[i]==PragmaProfile.fps(a))k=i;
                    PragmaProfile.fps(a,rates[Math.floorMod(k+n,rates.length)]);},false);
        String[] scalers={"GSR2 NEXT","GSR2 Classic","FSR 1","FSR 3.1",l("바이리니어","Bilinear")};
        row(l("3D 업스케일링","Reconstruction"),
                l("GSR2 NEXT는 이전 화면으로 계단과 깜빡임을 줄입니다. 720p 원본 1:1은 시간축 보정을 생략하고 최종 확대 필터만 사용합니다.",
                  "GSR2 NEXT uses frame history to reduce shimmer. At 720p, 1:1 skips temporal reconstruction before the display filter."),
                ()->PragmaProfile.size(a)==4 && PragmaProfile.scaler(a)==4?l("원본 1:1","Native 1:1"):scalers[PragmaProfile.scaler(a)],
                n->PragmaProfile.scaler(a,Math.floorMod(PragmaProfile.scaler(a)+n,scalers.length)),false);
        choose(l("화면 확대 필터","Display filter"),l("마지막 확대 단계에 적용합니다. 선명도는 SGSR 1, 낮은 부하는 바이리니어를 권장합니다.","Final scaling pass. Choose SGSR 1 for sharper edges or Bilinear to minimize work."),
                new String[]{l("바이리니어","Bilinear"),"SGSR 1",l("바이큐빅","Bicubic"),"FSR 1"},()->PragmaProfile.filter(a),n->PragmaProfile.filter(a,n));
        row(l("프레임 생성","Frame generation"),
                l("프리셋을 먼저 선택하세요. 경량 ×2는 두 화면을 비교합니다. GSR2 ×2는 3D 업스케일링 GSR2와 30 FPS에서 선택합니다(864p 제외). LSFG는 Lossless.dll이 필요합니다. 지연이나 잔상이 생길 수 있습니다.",
                  "Set after choosing a preset. Lite ×2 estimates motion. GSR2 ×2 needs GSR2 at 30 FPS (except 864p). LSFG needs your own Lossless.dll. May add latency or ghosting."),
                ()->{int x=Lsfg.selected(a,PragmaProfile.ID);
                    return x==3?"GSR2 ×2":x==2?l("경량 ×2","Lite ×2"):x==1?"LSFG":l("사용 안 함","Disabled");},
                n->{int x=Lsfg.selected(a,PragmaProfile.ID);
                    int[] options=PragmaProfile.canGsrFg(a)?new int[]{0,2,3,1}:new int[]{0,2,1};
                    int k=0;
                    for(int i=0;i<options.length;i++)if(options[i]==x)k=i;
                    int mode=options[Math.floorMod(k+n,options.length)];
                    if(mode==1 && !Lsfg.imported(a)){
                        new PadFocus.Builder(a).setTitle("LSFG")
                            .setMessage(l("보유한 Lossless.dll을 선택한 뒤 LSFG를 다시 선택하세요. 파일은 앱 내부에 저장합니다. 실제 호환성은 게임 실행 시 확인합니다.",
                                          "Import your Lossless.dll, then select LSFG again. The app keeps a private copy and checks compatibility at launch."))
                            .setNegativeButton(android.R.string.cancel,null)
                            .setPositiveButton(l("파일 선택","Choose file"),(d,v)->a.importLossless()).show();
                    }else Lsfg.engine(a,PragmaProfile.ID,mode);
                },false);
        toggle(l("성능 HUD","Performance HUD"),l("게임 위에 성능 정보를 표시합니다. 사이드 메뉴에서 표시 항목을 바꿀 수 있습니다.","Adjust the in-game performance readout in the side menu."),
                ()->PragmaProfile.hud(a),v->PragmaProfile.hud(a,v));
        choose(l("HUD 배치","HUD layout"),l("가로형은 화면 너비에 맞춰 FPS와 프레임 시간, GPU 시간을 우선합니다. 게임 사이드 메뉴에서도 변경할 수 있습니다.","Horizontal layout prioritizes FPS, frame time and GPU time. Switch layouts in-game too."),
                new String[]{l("세로형","Vertical"),l("가로형","Horizontal")},()->PragmaHud.strip(a)?1:0,i->PragmaHud.strip(a,i==1));
        link(l("HUD 미리보기","Preview HUD"),l("예시 수치로 HUD의 크기와 모양을 확인하세요.","See size and layout with sample readings."),()->PragmaHud.preview(a,this::refreshValues));
        link(l("GPU 드라이버","GPU driver"),l("시스템 드라이버나 설치한 드라이버를 선택하세요. 게임이 종료되면 설치한 Turnip과 비교하세요.","Select a driver for the next launch. If startup fails, compare with a compatible Turnip build."),a::chooseDriver);
    }
    private void option(int field,String name,String hint,String[] values,String[] display){
        choose(name,hint,display,()->Math.max(0,java.util.Arrays.asList(values).indexOf(PragmaProfile.detail(a,field))),
                i->PragmaProfile.detail(a,field,values[i]));
    }
    private void detail() {
        choose(l("퀄컴 호환 모드","Qualcomm compatibility"),
                l("시스템 드라이버는 기본 변환을 권장합니다. 화면이 비거나 종료되면 대체 변환으로 다시 실행하세요. GPU 진단 기록으로 느려질 수 있습니다. Turnip에는 적용되지 않습니다.",
                  "Use Standard with the stock driver. If the screen is blank or the app exits, try Alternate. GPU diagnostics may slow it down. Turnip is unaffected."),
                ko?new String[]{"기본 변환","대체 변환","사용 안 함"}:new String[]{"Standard","Alternate","Disabled"},
                ()->PragmaProfile.compilerMode(a),i->PragmaProfile.compilerMode(a,i));
        toggle(l("셰이더 준비 대기","Wait for shaders"),
                l("새 셰이더를 기다려 검은 물체나 누락을 줄입니다. 처음 보는 장면은 잠시 멈출 수 있습니다. 어느 쪽이든 캐시는 저장됩니다.",
                  "Wait for missing pipelines to prevent skipped draws. New scenes may pause. Both modes save the cache."),
                ()->!Prefs.psoAsync(a,PragmaProfile.ID),v->Prefs.psoAsync(a,PragmaProfile.ID,!v));
        String[] base=ko?new String[]{"원본","최적화","성능"}:new String[]{"Original","Optimized","Performance"};
        row(l("엔진 기본값","Engine profile"),
                l("이 항목을 바꾸면 아래의 그림자, 음영과 거리 설정을 다시 맞춥니다. 3D 해상도와 필터는 유지합니다.",
                  "Resets shadow, shading and distance settings together. Keeps resolution and filters."),
                ()->PragmaProfile.customDetail(a)?l("직접 조정","Custom"):base[PragmaProfile.profile(a)],
                n->PragmaProfile.profile(a,Math.floorMod(PragmaProfile.profile(a)+n,3)),false);
        option(0,l("그림자 해상도","Shadow map"),l("그림자 가장자리의 디테일을 정합니다. 낮출수록 메모리와 픽셀 처리량을 줄입니다.","Smaller maps cost less but soften shadow edges."),
                new String[]{"384","512","768","1024"},new String[]{"384 px","512 px","768 px","1024 px"});
        option(1,l("주변광 차폐","Ambient occlusion"),l("간접 음영 계산에 포함할 지오메트리 수입니다. 낮추면 작은 물체 주변의 음영이 줄어듭니다.","Limit geometry used for contact shading. Lower values can remove fine shadows."),
                new String[]{"32","64","96","128","256"},new String[]{"32","64","96","128","256"});
        option(2,l("원거리 디테일","Mesh detail"),l("낮추면 먼 물체를 단순하게 그립니다. 이동할 때 모양이 바뀌는 지점이 보일 수 있습니다.","Reduce geometry at distance. Detail transitions can become visible."),
                new String[]{"50","65","80","100"},new String[]{"50%","65%","80%","100%"});
        option(3,l("작은 물체 단순화","LOD threshold"),l("높이면 작은 물체를 더 일찍 단순화합니다.","Increase to simplify small objects sooner."),
                new String[]{"10","12","14","18"},new String[]{"10%","12%","14%","18%"});
        option(4,l("그림자 단순화","Shadow LOD bias"),l("높이면 그림자를 만드는 형상을 단순화합니다.","Increase to simplify shadow casters."),
                new String[]{"0","100","150","200"},new String[]{"0","+1.0","+1.5","+2.0"});
        toggle(l("반투명 그림자","Translucent shadows"),l("반투명 물체가 드리우는 그림자를 계산합니다.","Draw shadows for translucent surfaces."),
                ()->"1".equals(PragmaProfile.detail(a,5)),v->PragmaProfile.detail(a,5,v?"1":"0"));
        toggle(l("선택적 VRS","Selective VRS"),l("두 프리셋 모두 기본으로 꺼져 있습니다. 일부 장면에서 픽셀 연산을 줄이지만 화면이 흐려질 수 있고 성능 향상은 기기에 따라 다릅니다. 시스템 드라이버 호환 모드에서는 적용하지 않습니다.","Off in both presets. Reduces shading work in selected scenes but may blur details. Speed gains vary by device. Disabled in system compatibility mode."),
                ()->PragmaProfile.vrs(a),v->PragmaProfile.vrs(a,v));
        toggle(l("Turnip 가속","Turnip acceleration"),l("1080p 모드에서 읽기 전용 버퍼의 저장을 줄이고 명령 슬롯을 늘립니다. 여유 RAM이 충분하면 텍스처 교체 대기 완화를 위해 약 200 MB를 더 쓸 수 있습니다. 화면 이상이나 입력 지연이 생기면 끄세요.","Reduce read-only stores and use 12 queue slots in HD modes. Extra texture sets may use about 200 MB where memory allows. Disable for glitches or input lag."),
                ()->PragmaProfile.fast(a),v->PragmaProfile.fast(a,v));
        toggle(l("GPU 구간 기록","GPU profiling"),l("1080p 모드에서 240프레임마다 한 장의 GPU 처리 시간을 구간별로 기록합니다. 측정 프레임에는 약간의 부하가 생길 수 있습니다.","Profile GPU work every 240 frames in HD modes. The sampled frame may take slightly longer."),
                ()->PragmaProfile.trace(a),v->PragmaProfile.trace(a,v));
    }
    private void controls() {
        toggle(l("컨트롤러 진동","Controller vibration"),l("지원하는 게임과 컨트롤러에서 진동 피드백을 사용합니다.","Allow rumble on supported games and controllers."),
                ()->Prefs.rumble(a,PragmaProfile.ID),b->Prefs.rumble(a,PragmaProfile.ID,b));
        link(l("버튼 배치","Button mapping"),l("컨트롤러 입력을 변경합니다. 런처에서는 L1·R1으로 분류를 바꾸고 방향키로 값을 변경할 수 있습니다.","Map controller buttons. In the launcher, switch tabs with L1/R1 and change values with the D-pad."),
                ()->{if(game==null)PadMapUi.forDefault(a,()->{});else PadMapUi.forGame(a,game,()->{});});
    }
    private void languages() {
        row(l("게임 언어","Game language"),l("게임에 포함된 언어를 선택합니다. 일부 버전에서 지원하지 않는 언어는 적용되지 않을 수 있습니다.","Select a language supplied by the game. Availability depends on your game version."),()->{
            String s=PragmaProfile.language(a);
            return s==null?l("시스템","System"):"ko".equals(s)?"한국어":GameLanguage.name(s);
        },n->{
            String[] options={"ko","en-US","ja","zh-Hans","zh-Hant",null};
            int k=0;for(int i=0;i<options.length;i++)if(java.util.Objects.equals(options[i],PragmaProfile.language(a)))k=i;
            PragmaProfile.language(a,options[Math.floorMod(k+n,options.length)]);
        },false);
        row(l("런처 언어","Launcher language"),l("런처와 사이드 메뉴의 표시 언어를 변경합니다. 게임 언어는 별도로 저장합니다.","Change the launcher and side menu language independently of the game."),()->ko?"한국어":"English",
                n->Languages.apply(a,Languages.find(ko?Locale.ENGLISH:Locale.KOREAN)),false);
    }
    private void data() {
        boolean connected = PragmaDrive.configured(a);
        link(l("Google Drive로 로그 전송","Send log to Google Drive"),
                connected ? l("선택한 파일을 최신 실행 로그로 덮어씁니다. 게임 파일과 세이브는 보내지 않습니다.",
                        "Replace the chosen document with your latest run log. Game files and saves stay on this device.")
                    : l("Drive에서 저장할 폴더를 선택하세요. 다음부터 같은 파일에 최신 로그를 씁니다. 로그에는 기기 정보와 파일 경로가 포함될 수 있습니다.",
                        "Choose a folder in Drive. Future sends replace the same file. Logs may include device details and paths."),
                ()->PragmaDrive.send(a,false));
        if (connected) link(l("전송 위치 변경","Change destination"),l("새 위치에 최신 로그를 저장합니다. 취소하면 기존 연결을 유지합니다.",
                "Save the latest log in a new location. Cancel to keep the current connection."),()->PragmaDrive.send(a,true));
        // While preparation owns the game, keep only the job, saves and log accessible.
        if(!preparing) {
            if(game!=null) link(l("게임 파일 변경","Change game file"),l("다른 .nup 또는 .nsp 파일을 선택합니다. 준비가 끝나도 파일을 같은 위치에 두세요.","Choose another .nup or .nsp file and keep it in place after preparation."), a::pickNupHere);
            link(l("폴더에서 추가","Add from folder"),l("기본 게임과 업데이트가 있는 폴더를 선택합니다. 권한에 따라 기기 저장 공간에 복사할 수 있습니다.","Pick the folder with the base game and updates. A local copy may be needed depending on access."),a::openGameFolder);
            if(game!=null) link(l("셰이더 준비","Prepare shaders"),l("셰이더를 확인하고 필요한 작업을 안내합니다. 전체 변환에는 시간이 오래 걸릴 수 있습니다.","Check shader preparation options. Building the full library can take a while."),()->a.prepareShaders(game));
        }
        if(game!=null) {
            link(l("저장 데이터 백업","Back up save"),l("현재 사용자의 저장 데이터를 백업합니다.","Back up the current player's save."),()->SaveUi.backup(a,game));
            if(!preparing) link(l("저장 데이터 가져오기","Import save"),l("기존 앱에서 내보낸 저장 데이터를 선택합니다.","Select a save archive exported from another installation."),()->SaveUi.importPick(a,game));
        }
        if(!preparing) link(l("LSFG 파일 가져오기","Import LSFG file"),
                l("보유한 Lossless.dll을 가져오거나 교체합니다. 경량 ×2에는 필요하지 않습니다.",
                  "Import or replace your own Lossless.dll. Lite ×2 works without this file."),a::importLossless);
        link(l("로그 내보내기","Export log"),l("최근 실행 기록을 선택한 앱으로 공유합니다.","Share the most recent run log with an app you select."),a::exportRun);
    }
    private void system() {
        toggle(l("바로 실행","Quick launch"),l("게임 준비가 끝나면 다음에 앱을 열 때 자동으로 실행합니다. 사이드 메뉴에서 런처를 선택하면 이 화면으로 돌아옵니다.","Start a prepared game on a fresh app launch. Choose Launcher in the side menu to return."),
                ()->quick(a),v->local(a).edit().putBoolean("quick",v).apply());
        toggle(l("복귀 시 일시정지","Pause on return"),l("앱으로 돌아왔을 때 바로 게임이 진행되지 않게 합니다.","Keep the game paused when returning to the app."),
                ()->Prefs.pauseOnReturn(a,PragmaProfile.ID),b->Prefs.pauseOnReturn(a,PragmaProfile.ID,b));
        toggle(l("준비 중 화면 유지","Keep awake during setup"),l("셰이더를 준비하는 동안 화면 자동 꺼짐을 막습니다. 배터리 사용량이 늘 수 있습니다.","Prevent sleep while preparing shaders. May increase battery usage."),
                ()->Prefs.keepScreenPreparing(a),b->Prefs.keepScreenPreparing(a,b));
        link(l("실행 설정 초기화","Reset launch settings"),l("그래픽, FPS, HUD와 게임 언어를 처음 값으로 되돌립니다. 저장 파일은 유지합니다.","Restore the initial graphics, FPS, HUD and game language. Your saves are kept."),()->new PadFocus.Builder(a)
                .setTitle(l("실행 설정을 초기화할까요?","Reset launch settings?"))
                .setMessage(l("독 540p → 1080p, 30 FPS, GSR2 NEXT, SGSR 1, 한국어를 적용합니다. VRS와 프레임 생성은 끄고 성능 HUD는 켭니다.","Restore Docked 540p → 1080p, 30 FPS, GSR2 NEXT, SGSR 1 and Korean. Disable VRS and frame generation and enable the HUD."))
                .setPositiveButton(android.R.string.ok,(d,w)->{PragmaProfile.reset(a);show(0);})
                .setNegativeButton(android.R.string.cancel,null).show());
        link(l("업데이트 확인","Check for updates"),l("최신 정식 버전을 앱에서 내려받고 Android 설치 화면에서 업데이트합니다.","Download the latest release here and confirm installation in Android."),()->{
            if(Ondevice.busy(a)) {
                Toast.makeText(a,l("게임 준비가 끝난 뒤 업데이트하세요.","Finish preparation before updating."),Toast.LENGTH_LONG).show();
                return;
            }
            PragmaUpdate.check(a);
        });
    }
}
