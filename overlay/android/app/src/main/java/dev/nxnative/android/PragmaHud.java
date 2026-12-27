package dev.nxnative.android;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ReplacementSpan;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** A single measured visual for both the Vulkan present and Android fallback.
 * It reuses Overlay's half-second samples and never starts a polling loop. */
final class PragmaHud {
    static final int ICE=0xff80e4ff, GREEN=0xff96f1bc, GOLD=0xffffd591, LILAC=0xffc7baff;
    private static final int WHITE=0xfff6fbff, MUTED=0xffaed1e6;
    private static final String KEY="pragma_hud_strip";
    private static final Typeface BOLD=Typeface.create("sans-serif-medium",Typeface.BOLD);
    private PragmaHud() {}

    static boolean strip(Context c) { return Prefs.of(c).getBoolean(KEY,false); }
    static void strip(Context c,boolean value) { Prefs.of(c).edit().putBoolean(KEY,value).commit(); }
    static boolean korean(Context c) {
        return "ko".equals(c.getResources().getConfiguration().getLocales().get(0).getLanguage());
    }
    static TextView view(Context c) {
        TextView t=new TextView(c);
        t.setIncludeFontPadding(false);
        t.setTextSize(1);
        t.setGravity(Gravity.TOP | Gravity.END);
        t.setImportantForAccessibility(android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        t.setClickable(false);
        t.setFocusable(false);
        return t;
    }
    private static final class Cell {
        final String label, value;
        final int color;
        final boolean primary;
        final float width;
        Cell(String name,String reading,int ink,float w) {
            label=name; value=reading; color=ink; width=w;
            primary="FPS".equals(name) || "OUT".equals(name);
        }
    }

    static final class Frame {
        private final ArrayList<Cell> cells=new ArrayList<>(8);
        private int light;
        Frame signal(int color) { light=color; return this; }
        Frame add(String label,String value,int color,float width) {
            cells.add(new Cell(label,value,color,width)); return this;
        }
        Frame rate(float fps,float displayed,boolean generated,float ms) {
            add("FPS", fps<0 ? "--" : String.format(Locale.ROOT,"%.0f",fps),ICE,66);
            if(generated) add("OUT",String.format(Locale.ROOT,"%.0f",displayed),GREEN,66);
            if(ms>=0) add("FRAME",String.format(Locale.ROOT,"%.1f ms",ms),MUTED,85);
            return this;
        }
        CharSequence finish(Context c,boolean preview) {
            return finish(c,preview,0);
        }
        CharSequence finish(Context c,boolean preview,int availablePx) {
            if(cells.isEmpty()) {
                if(light==0)return null;
                add("CPU","●",light,48);
                light=0;
            }
            boolean wide=strip(c);
            android.graphics.Rect bounds=c.getSystemService(WindowManager.class).getCurrentWindowMetrics().getBounds();
            int width=bounds.width(), height=bounds.height();
            float dp=c.getResources().getDisplayMetrics().density;
            // In 1080p modes the Vulkan canvas is smaller than the physical display.
            // Budget bitmap pixels in its coordinate space so both HUD corners fit.
            if(!preview && PragmaProfile.fullHd(c) && width>1920 && height>1080 && width>height)
                dp*=Math.max(1920f/width,1080f/height);
            int budget=(int)(preview ? width*.74f : Math.max(98*dp,width-188*c.getResources().getDisplayMetrics().density));
            if(!preview && PragmaProfile.fullHd(c) && width>1920 && height>1080 && width>height)
                budget=Math.round(budget*Math.max(1920f/width,1080f/height));
            if(preview && availablePx>0) budget=availablePx;
            Face face=new Face(cells,light,wide,dp,Math.max(1,budget),height);
            // Include the layout, extent and signal even when all digits stay unchanged.
            StringBuilder key=new StringBuilder(wide?"H":"V").append(face.w).append('/').append(face.h).append('/').append(light);
            for (Cell v:cells) key.append(' ').append(v.label).append(' ').append(v.value).append('/').append(v.color);
            SpannableString out=new SpannableString(key.toString());
            out.setSpan(face,0,out.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            return out;
        }
    }
    private static final class Face extends ReplacementSpan {
        final List<Cell> cells;
        final int dot, count, w, h;
        final boolean wide;
        final float dp, width, height;
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        Face(List<Cell> data,int dot,boolean wide,float unit,int budget,int screenH) {
            this.cells=data; this.dot=dot; this.wide=wide;
            int n=0;
            float x=8,y=10;
            for(Cell cell:data) {
                if(wide && n>0 && (x+cell.width)*unit>budget)break;
                x+=cell.width; y+=cell.primary?31:21;
                n++;
            }
            count=n;
            width=wide?x:151;
            height=wide?50:y;
            dp=Math.min(unit,Math.min(budget/width,screenH*.76f/height));
            w=Math.max(1,Math.round(width*dp)); h=Math.max(1,Math.round(height*dp));
            p.setTypeface(BOLD);
        }
        @Override public int getSize(Paint paint,CharSequence text,int start,int end,Paint.FontMetricsInt fm){
            if(fm!=null) {fm.ascent=fm.top=-h;fm.descent=fm.bottom=fm.leading=0;}
            return w;
        }
        private void word(Canvas canvas,String s,float x,float baseline,float size,float limit,int ink,Paint.Align align){
            p.setTextAlign(align);p.setTextSize(size);p.setColor(ink);
            float measured=p.measureText(s);
            if(measured>limit)p.setTextSize(size*limit/measured);
            canvas.drawText(s,x,baseline,p);
        }
        @Override public void draw(Canvas canvas,CharSequence text,int start,int end,float x,int top,int y,int bottom,Paint paint){
            int state=canvas.save();
            canvas.translate(x,y-h);canvas.scale(dp,dp);
            p.setColor(0xe0091728);canvas.drawRoundRect(0,0,width,height,7,7,p);
            p.setColor(0xff3eafec);canvas.drawRoundRect(0,6,2.5f,height-6,1,1,p);
            float left=4,line=5;
            for(int i=0;i<count;i++) {
                Cell v=cells.get(i);
                boolean signal=i==0 && dot!=0;
                if(wide) {
                    if(i>0){p.setColor(0x524f98c9);canvas.drawRect(left,9,left+1,41,p);}
                    float mid=left+v.width/2;
                    if(signal){p.setColor(dot);canvas.drawCircle(mid-18,12,3.4f,p);}
                    word(canvas,v.label,mid+(signal?4:0),16,11,v.width-(signal?21:8),v.color,Paint.Align.CENTER);
                    word(canvas,v.value,mid,39,v.primary?23:16,v.width-8,v.primary?v.color:WHITE,Paint.Align.CENTER);
                    left+=v.width;
                } else {
                    float base=line+(v.primary?23:15);
                    if(signal){p.setColor(dot);canvas.drawCircle(13,base-5,3.5f,p);}
                    word(canvas,v.label,signal?20:10,base-(v.primary?2:0),v.primary?14:11,signal?31:40,v.color,Paint.Align.LEFT);
                    word(canvas,v.value,width-9,base,v.primary?24:14,90,v.primary?v.color:WHITE,Paint.Align.RIGHT);
                    line+=v.primary?31:21;
                    if(v.primary && i<count-1){p.setColor(0x524f98c9);canvas.drawRect(9,line,width-9,line+1,p);}
                }
            }
            canvas.restoreToCount(state);
        }
    }

    static void preview(Context c,Runnable changed) {
        boolean ko=korean(c);
        TextView example=view(c);
        example.setGravity(Gravity.CENTER);
        int pad=Math.round(c.getResources().getDisplayMetrics().density*12);
        example.setPadding(pad,pad,pad,pad);
        Frame sample=new Frame().signal(GREEN).rate(30,30,false,33.3f)
            .add("GPU","28.3 ms",GREEN,83).add("CPU","2.8 GHz",LILAC,84)
            .add("BAT","32° 76%",GOLD,87).add("APP","4.8 GB",MUTED,78)
            .add("RAM","8.5/16 GB",MUTED,101);
        example.setText(sample.finish(c,true));
        // Floating dialogs can be much narrower than the current activity, especially
        // in landscape. Use the final content width, excluding dialog and view padding.
        example.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
            int usable=r-l-v.getPaddingLeft()-v.getPaddingRight()-2;
            if(usable>0 && r-l!=or-ol) example.setText(sample.finish(c,true,usable));
        });
        android.app.AlertDialog dialog=new PadFocus.Builder(c).setTitle(ko?"성능 HUD 예시":"Sample HUD")
                .setView(example)
                .setNegativeButton(android.R.string.cancel,null)
                .setPositiveButton(strip(c)?(ko?"세로형 적용":"Use vertical"):(ko?"가로형 적용":"Use horizontal"),
                        (d,v)->{strip(c,!strip(c));changed.run();}).show();
        if(strip(c) && dialog.getWindow()!=null) {
            int width=c.getSystemService(WindowManager.class).getCurrentWindowMetrics().getBounds().width();
            int preferred=Math.round(c.getResources().getDisplayMetrics().density*728);
            dialog.getWindow().setLayout(Math.min(preferred,Math.round(width*.94f)),
                    android.view.ViewGroup.LayoutParams.WRAP_CONTENT);
        }
    }
}
