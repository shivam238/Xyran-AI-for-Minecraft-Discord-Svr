package ai.xyran;

import java.util.*;

// Small local sample, not a claim about who built it or a complete structure.
final class Survey {
    static final int SIDE=11, VOLUME=SIDE*SIDE*SIDE;
    final Map<String,Integer> blocks = new HashMap<>();
    final int[] heights = new int[SIDE*SIDE];
    int cursor, solid, skipped;
    int minX=SIDE,minY=SIDE,minZ=SIDE,maxX=-SIDE,maxY=-SIDE,maxZ=-SIDE;
    int dx(){return cursor%SIDE-SIDE/2;}
    int dy(){return cursor/(SIDE*SIDE)-SIDE/2;}
    int dz(){return (cursor/SIDE)%SIDE-SIDE/2;}
    void add(String block) {
        if (block==null) skipped++;
        else if (!block.isEmpty()) {
            // Omit valuable deposits and containers from material summaries.
            if(block.endsWith("_ore") || block.contains("chest") || block.contains("shulker") ||
                block.equals("ancient_debris") || block.equals("barrel")) block="other";
            blocks.merge(block,1,Integer::sum);
            minX=Math.min(minX,dx()); minY=Math.min(minY,dy()); minZ=Math.min(minZ,dz());
            maxX=Math.max(maxX,dx()); maxY=Math.max(maxY,dy()); maxZ=Math.max(maxZ,dz());
            solid++;
            heights[cursor%(SIDE*SIDE)]=dy()+SIDE/2+1;
        }
        cursor++;
    }
    String report(){
        StringJoiner top=new StringJoiner(", ");
        blocks.entrySet().stream().sorted(Map.Entry.<String,Integer>comparingByValue().reversed())
            .limit(4).forEach(e->top.add(e.getKey()+" x"+e.getValue()));
        String span = solid==0 ? "none" : (maxX-minX+1)+"x"+(maxY-minY+1)+"x"+(maxZ-minZ+1);
        long columns=Arrays.stream(heights).filter(h->h>0).count();
        return "11x11x11 sample: "+solid+" non-air blocks, span XYZ "+span+
            ", "+columns+"/121 columns occupied. Top: "+(solid==0?"none":top)+
            ". Unsampled: "+skipped+".";
    }
}
