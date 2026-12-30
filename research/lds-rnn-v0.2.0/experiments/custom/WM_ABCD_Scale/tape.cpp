// CPU, double, one thread. Same opcode interpreter for all arms.
// The reusable tape includes the backward pass through shared leaves.
#include <vector>
#include <cmath>
#include <algorithm>
using namespace std;
extern "C" void tape(int backward,int n,int p,int B,int T,int K,int L,
 const int* op,const int* out,const double* base,const double* w,const double* u,
 double* X,double* Z,const double* DX,const double* DZ,double* dw,double dt){
 vector<double> y(K*B),g(K*B);
 for(int j=0;j<K;j++) fill_n(&y[j*B],B,base[j]);
 for(int j=0;j<p;j++) fill_n(&y[(j+n+7)*B],B,w[j]);
 vector<double> carry(n*B);
 for(int t=0;t<T;t++){
  int s=backward?T-1-t:t;
  const double* v=u+s*7*B;double* x=X+s*n*B;
  copy_n(x,n*B,y.data());copy_n(v,7*B,y.data()+n*B);
  for(int l=0;l<L;l++){
   auto r=op+l*4;
   double *a=&y[r[1]*B],*b=&y[r[2]*B],*c=&y[r[3]*B];
   switch(r[0]){
   case 0:for(int j=0;j<B;j++)c[j]=a[j]+b[j];break;
   case 1:for(int j=0;j<B;j++)c[j]=a[j]-b[j];break;
   case 2:for(int j=0;j<B;j++)c[j]=a[j]*b[j];break;
   case 3:for(int j=0;j<B;j++)c[j]=a[j]/b[j];break;
   case 4:for(int j=0;j<B;j++)c[j]=1./(1.+exp(-a[j]));break;
   }
  }
  if(!backward){
   for(int i=0;i<n;i++) for(int j=0;j<B;j++)x[(n+i)*B+j]=x[i*B+j]+dt*y[out[i]*B+j];
   for(int i=0;i<7;i++) copy_n(&y[out[n+i]*B],B,Z+(s*7+i)*B);
   continue;
  }
  fill(g.begin(),g.end(),0.);
  for(int i=0;i<n;i++)for(int j=0;j<B;j++)g[out[i]*B+j]=dt*carry[i*B+j];
  for(int i=0;i<7;i++)copy_n(DZ+(s*7+i)*B,B,&g[out[n+i]*B]);
  for(int l=L-1;l>=0;l--){
   auto r=op+l*4;
   double *a=&y[r[1]*B],*b=&y[r[2]*B],*c=&y[r[3]*B];
   double *da=&g[r[1]*B],*db=&g[r[2]*B],*dc=&g[r[3]*B];
   switch(r[0]){
   case 0:for(int j=0;j<B;j++){da[j]+=dc[j];db[j]+=dc[j];}break;
   case 1:for(int j=0;j<B;j++){da[j]+=dc[j];db[j]-=dc[j];}break;
   case 2:for(int j=0;j<B;j++){da[j]+=dc[j]*b[j];db[j]+=dc[j]*a[j];}break;
   case 3:for(int j=0;j<B;j++){double v=dc[j]/b[j];da[j]+=v;db[j]-=v*c[j];}break;
   case 4:for(int j=0;j<B;j++)da[j]+=dc[j]*c[j]*(1-c[j]);break;
   }
  }
  for(int i=0;i<n*B;i++)carry[i]+=g[i]+DX[s*n*B+i];
  for(int i=0;i<p;i++)for(int j=0;j<B;j++)dw[i]+=g[(n+7+i)*B+j];
 }
}
