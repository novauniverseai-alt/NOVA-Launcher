package app.nova.pad;
import java.nio.file.*;
public class TestLink {
    static volatile boolean gotAck;
    static void hold(PadLink link,int mask,int frames)throws InterruptedException{
        for(int i=0;i<frames;i++){
            link.input(mask,0,0,0,0,3);
            Thread.sleep(10);
        }
    }
    public static void main(String[] args)throws Exception{
        String secret=new String(Files.readAllBytes(Paths.get("test.code")),"US-ASCII");
        PadLink link=new PadLink("127.0.0.1",secret,(s,d)->{ if(d>=0) gotAck=true; });
        link.start();
        for(int i=0;i<180&&!gotAck;i++)Thread.sleep(25);
        if(!gotAck)throw new AssertionError("No ACK");
        if(args.length==1&&args[0].equals("--edge")){
            hold(link,0,12);
            for(int n=0;n<20;n++){
                link.input(2,0,0,0,0,3);
                Thread.sleep(2);
                hold(link,0,6);
            }
            hold(link,8,165);
            hold(link,0,12);
            hold(link,1,12);
            hold(link,0,12);
        }else if(args.length==1){
            for(String row:Files.readAllLines(Paths.get(args[0]))){
                int[] v=java.util.Arrays.stream(row.split(" ")).mapToInt(Integer::parseInt).toArray();
                if(v.length!=6)throw new AssertionError("Expected six WebView fields");
                for(int i=0;i<12;i++){
                    link.input(v[0],v[1],v[2],v[3],v[4],v[5]);
                    Thread.sleep(10);
                }
            }
        }else for(int i=0;i<32;i++){
            link.input(2|(1<<17),24500,0,0,-24000,1);
            Thread.sleep(10);
        }
        link.shutdown();link.join(1000);
        System.out.println("OK signed ACK and client shutdown");
    }
}
