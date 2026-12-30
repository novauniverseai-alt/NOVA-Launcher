package app.nova.pad;
import java.nio.file.*;
public class TestLink {
    static volatile boolean gotAck;
    public static void main(String[] args)throws Exception{
        String secret=new String(Files.readAllBytes(Paths.get("test.code")),"US-ASCII");
        PadLink link=new PadLink("127.0.0.1",secret,(s,d)->{ if(d>=0) gotAck=true; });
        link.start();
        for(int i=0;i<180&&!gotAck;i++)Thread.sleep(25);
        if(!gotAck)throw new AssertionError("No ACK");
        for(int i=0;i<32;i++){
            link.input(2|(1<<17),24500,0,0,-24000,1);
            Thread.sleep(10);
        }
        link.shutdown();link.join(1000);
        System.out.println("OK signed ACK and disconnect during press");
    }
}
