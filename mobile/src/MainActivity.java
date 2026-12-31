package app.nova.pad;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.view.*;
import android.webkit.*;
import android.hardware.*;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.wifi.WifiManager;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.io.*;
import org.json.JSONObject;

public class MainActivity extends Activity implements SensorEventListener {
    private WebView screen;
    private SensorManager sensors;
    private volatile PadLink link;
    private PadLink previous;
    private boolean running;
    private String host="",code="";
    private int rotation;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        sensors=(SensorManager)getSystemService(SENSOR_SERVICE);
        screen=new WebView(this);
        screen.setBackgroundColor(Color.rgb(11,13,25));
        WebSettings s=screen.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setBlockNetworkLoads(true);
        s.setMediaPlaybackRequiresUserGesture(true);
        screen.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w,String url){return true;}
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest request){return true;}
        });
        screen.addJavascriptInterface(new Controls(),"Device");
        setContentView(screen);
        try(BufferedReader in=new BufferedReader(new InputStreamReader(getAssets().open("index.html"),"UTF-8"))){
            StringBuilder data=new StringBuilder();
            String line;
            while((line=in.readLine())!=null)data.append(line).append('\n');
            screen.loadDataWithBaseURL("https://nova-pad.invalid/",data.toString(),"text/html","UTF-8",null);
        }catch(IOException e){finish();}
    }
    private void js(String script){if(screen!=null)screen.evaluateJavascript(script,null);}
    private void stop(){
        PadLink old=link;link=null;
        if(old!=null){old.shutdown();previous=old;}
    }
    private final PadLink.Route route=new PadLink.Route(){
        @Override public AutoCloseable discovery(){
            WifiManager wifi=(WifiManager)getApplicationContext().getSystemService(WIFI_SERVICE);
            if(wifi==null)return null;
            WifiManager.MulticastLock lock=wifi.createMulticastLock("nova.pad.discovery");
            try{lock.acquire();}catch(SecurityException denied){return null;}
            return ()->{if(lock.isHeld())lock.release();};
        }
        @Override public void bind(DatagramSocket socket,InetAddress target) throws IOException{
            ConnectivityManager manager=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
            if(manager==null)return;
            for(Network network:manager.getAllNetworks()){
                NetworkCapabilities caps=manager.getNetworkCapabilities(network);
                if(caps==null||!caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                        ||caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN))continue;
                LinkProperties props=manager.getLinkProperties(network);
                if(props==null)continue;
                for(LinkAddress link:props.getLinkAddresses()){
                    if(PadLink.sameNetwork(link.getAddress(),target,link.getPrefixLength())){
                        network.bindSocket(socket);return;
                    }
                }
            }
            // A USB tether or Android hotspot uses the system's local route.
        }
    };
    private void start(){
        stop();
        if(!running||code.isEmpty())return;
        PadLink next=new PadLink(host,code,new PadLink.Listener(){
            public void status(final String text,final int delay){
                final Thread sender=Thread.currentThread();
                runOnUiThread(()->{if(sender==link)js("connection("+JSONObject.quote(text)+","+delay+")");});
            }
        },route);
        next.resumeKeys(previous);previous=null;link=next;next.start();
    }
    public class Controls {
        @JavascriptInterface public void connect(String ip,String pin){
            runOnUiThread(()->{host=ip;code=pin;start();});
        }
        @JavascriptInterface public void disconnect(){
            runOnUiThread(()->{host=code="";stop();previous=null;js("connection('Отключено',-1)");});
        }
        @JavascriptInterface public void input(int buttons,int x,int y,int u,int v,int mode){
            PadLink target=link;
            if(target!=null)target.input(buttons,x,y,u,v,mode);
        }
        @JavascriptInterface public void clear(int mode){
            PadLink target=link;
            if(target!=null)target.clear(mode);
        }
        @JavascriptInterface public void steer(boolean enabled){
            runOnUiThread(()->{
                sensors.unregisterListener(MainActivity.this);
                if(enabled&&running){
                    Sensor accel=sensors.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
                    if(accel==null||!sensors.registerListener(MainActivity.this,accel,SensorManager.SENSOR_DELAY_GAME))
                        js("noTilt()");
                }
            });
        }
    }
    @Override public void onSensorChanged(SensorEvent e){
        if(running){
            rotation=getWindowManager().getDefaultDisplay().getRotation();
            float value=e.values[1]*(rotation==Surface.ROTATION_270?1:-1);
            js("tilt("+value+")");
        }
    }
    @Override public void onAccuracyChanged(Sensor s,int accuracy){}
    @Override public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        if(focus)getWindow().getDecorView().setSystemUiVisibility(5894);
        else js("window.releaseAll && releaseAll()");
    }
    @Override public void onBackPressed(){js("if(window.back)window.back()");}
    @Override protected void onResume(){
        super.onResume();running=true;screen.onResume();
        js("if(window.resumePad)resumePad()");
        start();
    }
    @Override protected void onPause(){
        running=false;sensors.unregisterListener(this);stop();
        js("if(window.releaseAll)releaseAll()");screen.onPause();super.onPause();
    }
    @Override protected void onDestroy(){
        screen.removeJavascriptInterface("Device");screen.destroy();screen=null;
        super.onDestroy();
    }
}
