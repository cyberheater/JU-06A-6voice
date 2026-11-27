#include "dsplift_rt.h"
#include LIFT
/* argv: pitch saw pulse sub pw  -> prints N samples of the DCO output ([2012]) */
int main(int argc,char**argv){
  static LiftM M; memset(&M,0,sizeof M);
  double pitch=atof(argv[1]), saw=atof(argv[2]), pul=atof(argv[3]), sub=atof(argv[4]), pw=atof(argv[5]); int N=atoi(argv[6]);
  for(int n=0;n<N;n++){
    WR(&M,0x0121,pitch); WR(&M,0x0122,1.0); WR(&M,0x0123,pw);
    WR(&M,0x011d,saw); WR(&M,0x011c,pul); WR(&M,0x011e,sub);
    M.params[0xb1]=(argc>8?atof(argv[8]):0.0);
    dco(&M);
    if(n>=4096) printf("%.9g\n", RD(&M,0x2012));
    M.t++;
  }
  return 0;
}
