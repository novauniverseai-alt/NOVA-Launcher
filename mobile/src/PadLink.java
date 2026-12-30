package app.nova.pad;

import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.Arrays;
import java.util.ArrayDeque;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

// Shared by the Android app and the desktop protocol test.
public final class PadLink extends Thread {
    public interface Listener { void status(String text,int delay); }
    private final String host,code;
    private final Listener listener;
    private volatile boolean stopped;
    private volatile DatagramSocket socket;
    // Keep button edges between network ticks. Stick motion always uses the newest sample.
    private final ArrayDeque<Input> edges=new ArrayDeque<>();
    private Input latest=new Input(0,0,0,0,0,0);
    private int sentButtons,blocked;
    private boolean waitLeft,waitRight;
    private long holdUntil;
    private Mac mac;
    private final SecureRandom random=new SecureRandom();
    private static final int PORT=38479;
    private static long now(){return System.nanoTime()/1000000;}
    private static class Input {
        final int buttons,mode;
        final short[] axes;
        final long stamp=now();
        Input(int buttons,int x,int y,int u,int v,int mode){
            this.buttons=buttons;this.mode=mode;
            axes=new short[]{(short)x,(short)y,(short)u,(short)v};
        }
    }
    public PadLink(String host,String code,Listener listener){
        super("NOVA Pad");
        this.host=host;this.code=code;this.listener=listener;
        setDaemon(true);
    }
    private static boolean moved(int x,int y){
        return Math.abs(x)>4096||Math.abs(y)>4096;
    }
    private synchronized void rearm(){
        // Ignore controls held across a reconnect until the user releases them.
        blocked|=latest.buttons;
        waitLeft|=moved(latest.axes[0],latest.axes[1]);
        waitRight|=moved(latest.axes[2],latest.axes[3]);
        clear(latest.mode);
    }
    public synchronized void clear(int mode){
        edges.clear();holdUntil=0;sentButtons=0;
        latest=new Input(0,0,0,0,0,mode);
    }
    public synchronized void input(int buttons,int x,int y,int u,int v,int mode){
        blocked&=buttons;
        buttons&=~blocked;
        waitLeft&=moved(x,y);
        waitRight&=moved(u,v);
        if(waitLeft)x=y=0;
        if(waitRight)u=v=0;
        if(latest.mode!=mode)clear(mode);
        Input next=new Input(buttons,x,y,u,v,mode);
        if(buttons!=latest.buttons){
            if(edges.size()>=8)edges.clear();
            edges.addLast(next);
        }
        latest=next;
    }
    private synchronized Input snapshot(long time,boolean ready){
        if(!ready)return new Input(0,0,0,0,0,latest.mode);
        if(time-latest.stamp>200)rearm();
        // Do not replay a backlog after a stall or a mode change.
        if(!edges.isEmpty()&&time-edges.peekFirst().stamp>80){
            edges.clear();sentButtons=latest.buttons;holdUntil=0;
        }
        if(!edges.isEmpty() && (time>=holdUntil ||
                (sentButtons & ~edges.peekFirst().buttons)==0)){
            Input next=edges.removeFirst();
            // Keep taps visible for three nominal ticks. Chords can add buttons immediately.
            holdUntil=time+((next.buttons & ~sentButtons)!=0?24:0);
            sentButtons=next.buttons;
        }
        if(sentButtons==latest.buttons)return latest;
        short[] a=latest.axes;
        return new Input(sentButtons,a[0],a[1],a[2],a[3],latest.mode);
    }
    public void shutdown(){
        stopped=true;
        DatagramSocket s=socket;
        if(s!=null)s.close();
        interrupt();
    }
    static InetAddress local(String ip) throws Exception {
        String[] parts=ip.split("\\.",-1);
        if(parts.length!=4)throw new IllegalArgumentException();
        byte[] addr=new byte[4];
        for(int i=0;i<4;i++){
            if(!parts[i].matches("[0-9]{1,3}"))throw new IllegalArgumentException();
            int n=Integer.parseInt(parts[i]);
            if(n>255)throw new IllegalArgumentException();
            addr[i]=(byte)n;
        }
        InetAddress result=InetAddress.getByAddress(addr);
        if(!result.isSiteLocalAddress()&&!result.isLoopbackAddress())throw new IllegalArgumentException();
        return result;
    }
    private void send(ByteBuffer b) throws Exception {
        int n=b.position();
        mac.update(b.array(),0,n);
        b.put(mac.doFinal(),0,16);
        socket.send(new DatagramPacket(b.array(),n+16));
    }
    private ByteBuffer packet(char type){
        return ByteBuffer.allocate(49).put((byte)'N').put((byte)'P').put((byte)'1').put((byte)type);
    }
    private boolean valid(DatagramPacket p,int size,char type,byte[] challenge){
        byte[] data=p.getData();
        if(p.getLength()!=size+16||data[0]!='N'||data[1]!='P'||data[2]!='1'||data[3]!=type)return false;
        mac.update(data,0,size);
        if(!MessageDigest.isEqual(Arrays.copyOf(mac.doFinal(),16),Arrays.copyOfRange(data,size,size+16)))return false;
        return Arrays.equals(challenge,Arrays.copyOfRange(data,4,16));
    }
    public void run(){
        try {
            InetAddress address=local(host);
            if(!code.matches("[A-HJ-NP-Z2-9]{20}"))throw new IllegalArgumentException();
            mac=Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(code.getBytes(StandardCharsets.US_ASCII),"HmacSHA256"));
            while(!stopped){
                try(DatagramSocket s=new DatagramSocket()){
                    socket=s;
                    s.connect(address,PORT);
                    exchange();
                }catch(java.io.IOException e){
                    if(!stopped){listener.status("Нет связи · повтор…",-1);Thread.sleep(850);}
                }
            }
        }catch(InterruptedException ignored){
        }catch(Exception e){if(!stopped)listener.status("Проверьте IP и код",-1);}
    }
    private void exchange() throws Exception {
        byte[] hello=new byte[12],nonce=new byte[12];
        DatagramPacket reply=new DatagramPacket(new byte[80],80);
        long[] sent=new long[256];
        int tries=0;
        while(!stopped){
            listener.status(tries++<3?"Подключение…":"Проверьте IP, код и USB",-1);
            random.nextBytes(hello);
            send(packet('H').put(hello));
            socket.setSoTimeout(650);
            reply.setLength(80);
            try{socket.receive(reply);}catch(SocketTimeoutException e){continue;}
            if(!valid(reply,28,'C',hello))continue;
            System.arraycopy(reply.getData(),16,nonce,0,12);
            int seq=0,acked=0;
            long last=now(),display=0;
            while(!stopped&&now()-last<600){
                long time=now();
                Input state=snapshot(time,acked!=0);
                ByteBuffer out=packet('I').put(nonce).putInt(++seq).putInt(state.buttons);
                for(short axis:state.axes)out.putShort(axis);
                sent[seq&255]=time;
                send(out.put((byte)state.mode));
                long next=time+8;
                while(!stopped&&now()<next){
                    socket.setSoTimeout((int)Math.max(1,next-now()));
                    reply.setLength(80);
                    try{socket.receive(reply);}catch(SocketTimeoutException e){break;}
                    if(!valid(reply,20,'A',nonce))continue;
                    int id=ByteBuffer.wrap(reply.getData()).getInt(16);
                    if(id<=acked||id>seq||seq-id>=256)continue;
                    if(acked==0)rearm();
                    acked=id;last=now();tries=0;
                    if(last-display>450){
                        listener.status("Подключено",(int)(last-sent[id&255]));
                        display=last;
                    }
                    if(id==seq)break;
                }
                long wait=next-now();
                if(wait>0)Thread.sleep(wait);
            }
        }
    }
}
