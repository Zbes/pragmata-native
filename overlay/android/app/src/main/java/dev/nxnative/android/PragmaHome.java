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
    private Runnable poll;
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
    private static final class Backdrop extends View {
        private final Bitmap art;
        private final Paint ink = new Paint(Paint.FILTER_BITMAP_FLAG);
        private Shader wash;
        private final Rect src = new Rect(), dst = new Rect();
        Backdrop(Context c) {
            super(c);
            art = BitmapFactory.decodeResource(getResources(),R.drawable.pragmata);
            setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }
        @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
            wash = new LinearGradient(0,0,w,h*0.16f,new int[]{0xff021524,0xf0052337,0xb3001b32,0x9603182a},
                    new float[]{0,0.29f,0.65f,1},Shader.TileMode.CLAMP);
            int s = Math.max((int)(h*1.30f),(int)(w*0.70f));
            int x = w>h ? w-(int)(s*.85f) : w-(int)(s*.64f);
            src.set(0,art.getHeight()/5,art.getWidth(),art.getHeight());
            dst.set(x,0,x+s,(int)(s*.8f));
        }
        @Override protected void onDraw(Canvas c) {
            c.drawColor(0xff154672);
            ink.setShader(null); ink.setColor(0xffffffff);
            c.drawBitmap(art,src,dst,ink);
            ink.setShader(wash); c.drawRect(0,0,getWidth(),getHeight(),ink);
            ink.setShader(null); ink.setColor(0x3800101b);
            c.drawRect(0,0,getWidth(),getHeight(),ink);
        }
    }
    static View background(Context c) { return new Backdrop(c); }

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
        String[] names = ko ? new String[]{"그래픽","조작","언어","데이터","시스템"} :
                                new String[]{"Graphics","Controls","Language","Data","System"};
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
        if(narrow) {help.setMaxLines(3);help.setEllipsize(TextUtils.TruncateAt.END);}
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
            jobText=word("",13,WHITE,false); jobText.setMaxLines(1);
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
    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        if(preparing) {
            poll=new Runnable() { @Override public void run() {
                if(!isAttachedToWindow() || !Ondevice.showing()) return;
                String s=Ondevice.progressLine();
                float p=Ondevice.progress();
                jobText.setText((p>=0 ? Math.round(100*p)+"%   " : "") + s);
                progress.setIndeterminate(p<0);
                if(p>=0)progress.setProgress(Math.round(1000*p));
                postDelayed(this,750);
            }};
            post(poll);
        }
    }
    @Override protected void onDetachedFromWindow() {
        if(poll!=null) removeCallbacks(poll);
        super.onDetachedFromWindow();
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
        else if(tab==1)controls();
        else if(tab==2)languages();
        else if(tab==3)data();
        else system();
        if(!isInTouchMode() && !rows.isEmpty()) rows.get(0).requestFocus();
    }
    boolean keys(KeyEvent e) {
        int k=e.getKeyCode();
        if(k==KeyEvent.KEYCODE_BUTTON_START) {
            if(e.getAction()==KeyEvent.ACTION_UP)start.performClick();
            return true;
        }
        int step=PadFocus.tabStep(k);
        if(step==0)return false;
        if(e.getAction()==KeyEvent.ACTION_DOWN && e.getRepeatCount()==0)
            show(Math.floorMod(tab+step,tabs.size()));
        return true;
    }
    private void graphics() {
        choose(l("그래픽 프리셋","Graphics preset"),l("게임 엔진의 그래픽 품질을 선택합니다. 기본값은 최적화입니다. 변경한 설정은 다음 게임 시작 시 적용됩니다.","Choose an engine quality preset. Optimized is the default. Changes apply on the next launch."),
                ko?new String[]{"원본","최적화","성능"}:new String[]{"Original","Optimized","Performance"},
                ()->PragmaProfile.profile(a), n->PragmaProfile.profile(a,n));
        choose(l("출력 해상도","Output resolution"),l("720p에서 기본 3D 화면은 640 × 360으로 그린 뒤 1280 × 720으로 확대합니다. HUD는 출력 해상도를 사용합니다.","At 720p, the base 640 × 360 scene is reconstructed to 1280 × 720. The HUD uses the output resolution."),
                new String[]{"720p","864p"},()->PragmaProfile.output(a)==720?0:1,n->PragmaProfile.output(a,n==0?720:864));
        int[] rates={20,30,40,45,60};
        row(l("프레임 레이트","Frame rate"),l("원본 프레임의 상한입니다. 30 FPS에서는 한 프레임에 약 33.3ms를 사용할 수 있습니다. 프레임 생성은 처음에 꺼져 있습니다.","Caps game frames. 30 FPS gives each frame about 33.3 ms. Frame generation starts off."),
                ()->PragmaProfile.fps(a)+" FPS",n->{int k=0;for(int i=0;i<rates.length;i++)if(rates[i]==PragmaProfile.fps(a))k=i;
                    PragmaProfile.fps(a,rates[Math.floorMod(k+n,rates.length)]);},false);
        choose(l("업스케일링","Upscaling"),l("작은 3D 화면을 출력 크기로 복원합니다. Snapdragon 8 Elite에는 GSR2 NEXT를 기본으로 사용합니다.","Reconstruct the 3D scene at the output size. GSR2 NEXT is the initial choice for Snapdragon 8 Elite."),
                new String[]{"GSR2 NEXT","GSR2 Classic","FSR 1","FSR 3.1",l("바이리니어","Bilinear")},()->PragmaProfile.scaler(a),n->PragmaProfile.scaler(a,n));
        toggle(l("성능 HUD","Performance HUD"),l("게임 위에 성능 정보를 표시합니다. 표시 항목은 게임의 사이드 메뉴에서 설정할 수 있습니다.","Display performance during play. Change the metrics in the in-game side menu."),
                ()->PragmaProfile.hud(a),v->PragmaProfile.hud(a,v));
        link(l("GPU 드라이버","GPU driver"),l("기본 드라이버와 직접 설치한 드라이버를 선택합니다. 새 드라이버는 다음 실행부터 사용합니다.","Select the system driver or a driver you installed. Changes apply at launch."),a::chooseDriver);
        if(game!=null)link(l("상세 설정","Advanced settings"),l("게임별 그래픽, 화면, 저장 데이터를 관리합니다.","Manage game graphics, display and saves."),()->a.manageGame(game));
    }

    private void controls() {
        toggle(l("컨트롤러 진동","Controller vibration"),l("지원하는 게임과 컨트롤러에서 진동 피드백을 사용합니다.","Allow rumble on supported games and controllers."),
                ()->Prefs.rumble(a,PragmaProfile.ID),b->Prefs.rumble(a,PragmaProfile.ID,b));
        link(l("버튼 배치","Button mapping"),l("컨트롤러 입력을 변경합니다. 런처에서는 L1·R1으로 분류를 바꾸고 방향키로 값을 변경할 수 있습니다.","Map controller buttons. In the launcher, switch tabs with L1/R1 and change values with the D-pad."),
                ()->{if(game==null)PadMapUi.forDefault(a,()->{});else PadMapUi.forGame(a,game,()->{});});
        toggle(l("메뉴 효과음","Menu sounds"),l("메뉴를 이동하거나 선택할 때 효과음을 재생합니다.","Play sounds when moving or selecting menu items."),
                ()->Prefs.uiSounds(a),v->Prefs.uiSounds(a,v));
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
        link(l("게임 파일 선택","Choose game file"),l("본인이 보유한 .nup 또는 .nsp 파일을 엽니다. 준비한 뒤에도 파일을 같은 위치에 두세요.","Select your .nup or .nsp file. Leave it in place after preparation."),a::pickNupHere);
        link(l("폴더에서 추가","Add from folder"),l("보유한 게임의 폴더 또는 파일을 추가하고 기기에서 실행을 준비합니다.","Add a folder or file and prepare it on this device."),a::addGame);
        if(game!=null) {
            link(l("저장 데이터 백업","Back up save"),l("현재 사용자의 저장 데이터를 백업합니다.","Back up the current player's save."),()->SaveUi.backup(a,game));
            link(l("저장 데이터 가져오기","Import save"),l("기존 앱에서 내보낸 저장 데이터를 선택합니다.","Select a save archive exported from another installation."),()->SaveUi.importPick(a,game));
            link(l("게임 관리","Manage game"),l("게임 파일, 셰이더와 저장 데이터를 관리합니다.","Manage game files, shaders and saves."),()->a.manageGame(game));
        }
        link(l("로그 내보내기","Export log"),l("최근 실행 기록을 선택한 앱으로 공유합니다.","Share the most recent run log with an app you select."),a::exportRun);
    }
    private void system() {
        toggle(l("바로 실행","Quick launch"),l("게임 준비가 끝나면 다음에 앱을 열 때 자동으로 실행합니다. 사이드 메뉴에서 런처를 선택하면 이 화면으로 돌아옵니다.","Start a prepared game on a fresh app launch. Choose Launcher in the side menu to return."),
                ()->quick(a),v->local(a).edit().putBoolean("quick",v).apply());
        link(l("실행 설정 초기화","Reset launch settings"),l("그래픽, FPS, HUD와 게임 언어를 처음 값으로 되돌립니다. 저장 파일은 유지합니다.","Restore the initial graphics, FPS, HUD and game language. Your saves are kept."),()->new PadFocus.Builder(a)
                .setTitle(l("실행 설정을 초기화할까요?","Reset launch settings?"))
                .setMessage(l("720p, 30 FPS, GSR2 NEXT, 최적화, 한국어를 적용합니다. 프레임 생성은 끄고 성능 HUD는 켭니다.","Restore 720p, 30 FPS, GSR2 NEXT, Optimized and Korean. Turn off frame generation and enable the HUD."))
                .setPositiveButton(android.R.string.ok,(d,w)->{PragmaProfile.reset(a);show(0);})
                .setNegativeButton(android.R.string.cancel,null).show());
        link(l("앱 상세 설정","App settings"),l("저장 공간, 사용자, 장치와 호환성 설정을 엽니다.","Open storage, player, device and compatibility settings."),()->a.page(true));
        link(l("업데이트 확인","Check for updates"),l("브라우저에서 이 앱의 최신 정식 릴리즈를 엽니다.","Open this project's latest stable release in your browser."),()->a.openLink("https://github.com/Zbes/pragmata-native/releases/latest"));
    }
}
