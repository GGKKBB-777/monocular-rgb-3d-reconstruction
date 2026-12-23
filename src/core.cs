// CPU kernels. All vectors use world millimetres, except projected coordinates.
using System;
using System.IO;
using System.Threading.Tasks;
using System.Diagnostics;
struct V {
 public double x,y,z;
 public V(double a,double b,double c){x=a;y=b;z=c;}
 public static V operator +(V a,V b){return new V(a.x+b.x,a.y+b.y,a.z+b.z);}
 public static V operator -(V a,V b){return new V(a.x-b.x,a.y-b.y,a.z-b.z);}
 public static V operator *(V a,double b){return new V(a.x*b,a.y*b,a.z*b);}
 public double dot(V b){return x*b.x+y*b.y+z*b.z;}
 public double sq(){return dot(this);}
 public V cross(V b){return new V(y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x);}
 public V unit(){return this*(1/Math.Max(1e-15,Math.Sqrt(sq())));}
 public double axis(int k){return k==0?x:k==1?y:z;}
}
class Core {
 static BinaryReader r;
 static FileStream dst;
 static int W,K;
 static double[][] P;
 static ParallelOptions opt=new ParallelOptions{MaxDegreeOfParallelism=6};
 static int I(){return r.ReadInt32();}
 static double D(){return r.ReadDouble();}
 static V vec(){return new V(D(),D(),D());}
 static V[] vectors(int n){V[] a=new V[n];for(int i=0;i<n;i++)a[i]=vec();return a;}
 static void emit(Array a){
  int n=Buffer.ByteLength(a);byte[] t=new byte[Math.Min(n,1048576)];
  for(int i=0;i<n;i+=t.Length){int k=Math.Min(n-i,t.Length);Buffer.BlockCopy(a,i,t,0,k);dst.Write(t,0,k);}
 }
 static V proj(double[] p,V a){
  double z=p[8]*a.x+p[9]*a.y+p[10]*a.z+p[11];
  return new V((p[0]*a.x+p[1]*a.y+p[2]*a.z+p[3])/z,(p[4]*a.x+p[5]*a.y+p[6]*a.z+p[7])/z,z);
 }
 static void cameras(){
  P=new double[K][];
  for(int i=0;i<K;i++){P[i]=new double[12];for(int j=0;j<12;j++)P[i][j]=D();}
 }
 static void raster(){
  int n=I(),m=I();cameras();V[] v=vectors(n);
  int[] f=new int[3*m];for(int i=0;i<f.Length;i++)f[i]=I();
  float[] depth=new float[K*W*W];int[] id=new int[depth.Length];
  Parallel.For(0,K,opt,k=>{
   V[] u=new V[n];for(int i=0;i<n;i++)u[i]=proj(P[k],v[i]);
   for(int j=0;j<m;j++){
    V a=u[f[3*j]],b=u[f[3*j+1]],c=u[f[3*j+2]],e=b-a,h=c-a;
    double det=e.x*h.y-e.y*h.x;if(Math.Abs(det)<1e-10)continue;
    int l=Math.Max(0,(int)Math.Ceiling(Math.Min(a.x,Math.Min(b.x,c.x))));
    int t=Math.Max(0,(int)Math.Ceiling(Math.Min(a.y,Math.Min(b.y,c.y))));
    int R=Math.Min(W-1,(int)Math.Max(a.x,Math.Max(b.x,c.x)));
    int B=Math.Min(W-1,(int)Math.Max(a.y,Math.Max(b.y,c.y)));
    for(int y=t;y<=B;y++)for(int x=l;x<=R;x++){
     double s=((x-a.x)*h.y-(y-a.y)*h.x)/det, q=((y-a.y)*e.x-(x-a.x)*e.y)/det;
     if(s< -1e-8||q< -1e-8||s+q>1.00000001)continue;
     float z=(float)(1/((1-s-q)/a.z+s/b.z+q/c.z));int ii=(k*W+y)*W+x;
     if(depth[ii]==0||z<depth[ii]){depth[ii]=z;id[ii]=j+1;}
    }
   }
  });emit(depth);emit(id);
 }
 static void hull(){
  int n=I();double step=D();V start=vec();cameras();byte[] mask=r.ReadBytes(K*W*W);
  byte[] grid=new byte[n*n*n];
  Parallel.For(0,n,opt,x=>{
   for(int y=0;y<n;y++)for(int z=0;z<n;z++){
    V v=start+new V(x,y,z)*step;
    for(int j=0;j<K;j++){
     int k=(j*17)%K;V u=proj(P[k],v);
     int a=(int)(u.x+.5),b=(int)(u.y+.5);
     if(a<0||b<0||a>=W||b>=W||mask[(k*W+b)*W+a]==0)break;
     if(j==K-1)grid[(x*n+y)*n+z]=1;
    }
   }
  });emit(grid);
 }
 static byte[] rgb;
 static V pix(int i){return new V(rgb[i],rgb[i+1],rgb[i+2]);}
 static V photo(int k,V point){
  V u=proj(P[k],point); int x=(int)u.x,y=(int)u.y;
  if(x<0||y<0||x>=W-1||y>=W-1)return new V(0,0,0);
  double dx=u.x-x,dy=u.y-y; int i=((k*W+y)*W+x)*3,j=i+W*3;
  return (pix(i)*(1-dx)+pix(i+3)*dx)*(1-dy)+(pix(j)*(1-dx)+pix(j+3)*dx)*dy;
 }
 // Measure inter-view dispersion of five corresponding samples in a tangent patch.
 static double loss(int[] cams,V p,V a,V b,out double contrast,out V mean){
  double cost=0,amp=0;V center=new V();int m=cams.Length;
  for(int s=0;s<5;s++){
   V q=s==0?p:s==1?p+a:s==2?p-a:s==3?p+b:p-b;
   V sum=new V();double sq=0;
   for(int j=0;j<m;j++){V col=photo(cams[j],q);sum=sum+col;sq+=col.sq();}
   V avg=sum*(1.0/m);cost+=Math.Max(0,sq/m-avg.sq());
   if(s==0)center=avg;else amp+=(avg-center).sq();
  }
  contrast=Math.Sqrt(amp/12);mean=center;return Math.Sqrt(cost/15);
 }
 static void match(){
  int n=I(),m=I(),steps=I();double step=D(),offset=D(),radius=D();
  cameras();V[] v=vectors(n),norm=vectors(n);
  int[][] cams=new int[n][];for(int i=0;i<n;i++){cams[i]=new int[m];for(int j=0;j<m;j++)cams[i][j]=I();}
  rgb=r.ReadBytes(K*W*W*3);double[] result=new double[n*7];
  Parallel.For(0,n,opt,i=>{
   V d=norm[i],a=d.cross(Math.Abs(d.z)<.85?new V(0,0,1):new V(0,1,0)).unit()*radius,b=d.cross(a);
   double best=1e9,alt=1e9,amp;int t=0;V color;
   double[] costs=new double[steps];
   for(int s=0;s<steps;s++){
    double val=loss(cams[i],v[i]+d*(offset+s*step),a,b,out amp,out color);
    costs[s]=val;if(val<best){best=val;t=s;}
   }
   for(int s=0;s<steps;s++)if(Math.Abs(s-t)*step>=1.4)alt=Math.Min(alt,costs[s]);
   double h=t;
   if(t>0&&t<steps-1)h+=.5*(costs[t-1]-costs[t+1])/Math.Max(1e-9,costs[t-1]+costs[t+1]-2*best);
   double move=offset+h*step;
   best=loss(cams[i],v[i]+d*move,a,b,out amp,out color);
   int l=7*i;result[l]=move;result[l+1]=best;result[l+2]=alt;result[l+3]=amp;
   result[l+4]=color.x;result[l+5]=color.y;result[l+6]=color.z;
  });emit(result);
 }
 // Closest point on a triangle and bounding volume hierarchy for evaluation only.
 class Node{public V lo,hi;public int start,end;public Node a,b;}
 static V[] vertices,centers;
 static int[] faces,order;
 static V Min(V a,V b){return new V(Math.Min(a.x,b.x),Math.Min(a.y,b.y),Math.Min(a.z,b.z));}
 static V Max(V a,V b){return new V(Math.Max(a.x,b.x),Math.Max(a.y,b.y),Math.Max(a.z,b.z));}
 static Node build(int start,int end){
  Node node=new Node();node.start=start;node.end=end;
  V lo=vertices[faces[order[start]*3]],hi=lo;
  for(int i=start;i<end;i++)for(int k=0;k<3;k++){
   V v=vertices[faces[order[i]*3+k]];lo=Min(lo,v);hi=Max(hi,v);
  }
  node.lo=lo;node.hi=hi;
  if(end-start>8){
   V size=hi-lo;int axis=size.x>size.y?0:1;if(size.z>size.axis(axis))axis=2;
   double mid=(lo+hi).axis(axis)*.5;int split=start;
   for(int j=start;j<end;j++)if(centers[order[j]].axis(axis)<mid){
    int tmp=order[split];order[split++]=order[j];order[j]=tmp;
   }
   if(split==start||split==end)split=(start+end)/2;
   node.a=build(start,split);node.b=build(split,end);
  }
  return node;
 }
 static double box(Node node,V p){return (p-Max(node.lo,Min(node.hi,p))).sq();}
 static void nearest(Node node,V p,ref double best,ref int id,ref V weights){
  if(node.a!=null){
   Node l=node.a,h=node.b;if(box(l,p)>box(h,p)){l=node.b;h=node.a;}
   if(box(l,p)<best)nearest(l,p,ref best,ref id,ref weights);
   if(box(h,p)<best)nearest(h,p,ref best,ref id,ref weights);return;
  }
  for(int j=node.start;j<node.end;j++){
   int i=order[j];V a=vertices[faces[3*i]],b=vertices[faces[3*i+1]],c=vertices[faces[3*i+2]];
   V e=b-a,f=c-a,q=p-a;
   double u=e.sq(),v=e.dot(f),w=f.sq(),d=q.dot(e),h=q.dot(f),det=u*w-v*v;
   double s=(w*d-v*h)/det,t=(u*h-v*d)/det;
   if(det>1e-16&&s>=0&&t>=0&&s+t<=1){
    double dist=(q-e*s-f*t).sq();if(dist<best){id=i;best=dist;weights=new V(1-s-t,s,t);}
   }else for(int k=0;k<3;k++){
    V x=k==0?a:k==1?b:c;V edge=(k==0?b:k==1?c:a)-x;
    double r=Math.Max(0,Math.Min(1,(p-x).dot(edge)/Math.Max(edge.sq(),1e-20)));
    double dist=(p-x-edge*r).sq();
    if(dist<best){id=i;best=dist;weights=k==0?new V(1-r,r,0):k==1?new V(0,1-r,r):new V(r,0,1-r);}
   }
  }
 }
 static void distances(){
  int n=I();vertices=vectors(K);faces=new int[W*3];for(int i=0;i<W*3;i++)faces[i]=I();
  V[] points=vectors(n);centers=new V[W];order=new int[W];
  for(int i=0;i<W;i++){order[i]=i;centers[i]=(vertices[faces[3*i]]+vertices[faces[3*i+1]]+vertices[faces[3*i+2]])*(1.0/3);}
  Node root=build(0,W);double[] dsts=new double[n*5];
  Parallel.For(0,n,opt,i=>{
   double best=double.MaxValue;int j=-1;V w=new V();
   nearest(root,points[i],ref best,ref j,ref w);
   dsts[5*i]=Math.Sqrt(best);dsts[5*i+1]=j;dsts[5*i+2]=w.x;dsts[5*i+3]=w.y;dsts[5*i+4]=w.z;
  });emit(dsts);
 }
 static void Main(string[] args){
  using(r=new BinaryReader(File.OpenRead("i")))using(dst=File.Create("o")){
   K=I();W=I();
   switch(args[0]){case "raster":raster();break;case "hull":hull();break;case "match":match();break;case "dist":distances();break;default:throw new Exception();}
  }
  Console.WriteLine(args[0]+" peak MiB "+(Process.GetCurrentProcess().PeakWorkingSet64/1048576));
 }
}
