// Specialized SPMSM_001 P7/P9 step. External code supplies ALL carrier edges,
// dead-time states and periodic spline coefficients. No controller in this file.
#include <algorithm>
#include <array>
#include <cmath>

namespace {
constexpr double half_tick = 25e-6, J = .002, damping = 1.e-5;
constexpr double rad_to_deg = 57.29577951308232, sqrt3 = 1.7320508075688772;

struct Field {
    double alpha=0, beta=0, torque=0, br=0, bt=0;
    // Exact local bilinear current tangent, transformed to stationary coordinates.
    double aa=0, ab=0, ba=0, bb=0;
};
struct Map {
    const double *c, *offset;
    int packets;
    double zero;
    bool eval(double a, double b, double theta, Field &out) const {
        out = {};
        const double weight=1./packets;
        // Center as well as every local d,q must be inside the characterized box.
        for (int k=-1; k<packets; ++k) {
            double angle=theta+(k<0?0:offset[k]);
            double frame=zero+4*angle, co=std::cos(frame), si=std::sin(frame);
            double d=a*co+b*si, q=b*co-a*si;
            if (!(std::abs(d)<=.600000000001 && std::abs(q)<=1.500000000001)) return false;
            if (k<0) continue;
            double x=std::fmod(angle*rad_to_deg,90.);
            if (x<0) x+=90;
            int i=std::min(89,int(x)), di=d>=0, qi=q>=0;
            x-=i;
            double fd=std::clamp(d/.6+(1-di),0.,1.);
            double fq=std::clamp(q/1.5+(1-qi),0.,1.);
            auto at=[&](int j,int y,int z){
                const double *p=c+4*(((i*3+di+y)*3+qi+z)*6+j);
                return ((p[0]*x+p[1])*x+p[2])*x+p[3];
            };
            double v[6], dd[2], dq[2];
            for(int j:{0,1,3,4,5}) {
                double u=at(j,0,0), r=at(j,0,1)-u;
                double w=at(j,1,0), s=at(j,1,1)-w;
                double lo=u+fq*r, hi=w+fq*s;
                v[j]=weight*(lo+fd*(hi-lo));
                if(j<2) {
                    dd[j]=weight*(hi-lo)/.6;
                    dq[j]=weight*(r+fd*(s-r))/1.5;
                }
            }
            out.alpha+=co*v[0]-si*v[1]; out.beta+=si*v[0]+co*v[1];
            out.torque+=v[3]; out.br+=v[4]; out.bt+=v[5];
            double ad=co*dd[0]-si*dd[1], aq=co*dq[0]-si*dq[1];
            double bd=si*dd[0]+co*dd[1], bq=si*dq[0]+co*dq[1];
            out.aa+=ad*co-aq*si; out.ab+=ad*si+aq*co;
            out.ba+=bd*co-bq*si; out.bb+=bd*si+bq*co;
        }
        return true;
    }
};

struct State {
    double a,b,theta,w,bus,tw,tc;  // temperatures relative to ambient
    Field field;
    std::array<double,3> abc() const {
        return {a, -.5*a+sqrt3*.5*b, -.5*a-sqrt3*.5*b};
    }
};

// Implicit trapezoidal flux and angular momentum. Refresh angle and angular
// velocity alongside the 2x2 current solve, checking both residuals every time.
int step(const Map &map, const State &old, State &next, double h, double va,
         double vb, double r, double load) {
    for(int j=0;j<16;++j) {
        next.theta=old.theta+h*.5*(old.w+next.w);
        auto &f=next.field;
        if (!map.eval(next.a,next.b,next.theta,f)) return 1;
        double fa=f.alpha-old.field.alpha-h*(va-r*.5*(old.a+next.a));
        double fb=f.beta-old.field.beta-h*(vb-r*.5*(old.b+next.b));
        double dw=next.w-old.w-h*.5/J*(f.torque+old.field.torque-2*load-damping*(old.w+next.w));
        if(std::abs(fa)<4e-16 && std::abs(fb)<4e-16 && std::abs(dw)<2e-13) return 0;
        double m=f.aa+h*.5*r, n=f.bb+h*.5*r, det=m*n-f.ab*f.ba;
        if (!(det>1.e-12)) return 2;
        next.a-=(n*fa-f.ab*fb)/det;
        next.b-=(m*fb-f.ba*fa)/det;
        next.w-=dw/(1+h*.5*damping/J);
    }
    return 3;
}


// P9 diode supply, receptive branch, capacitor and implicit two-node thermal law.
double vmid(double bus,double current,double h) {
    double k=h/(2*80e-6), free=bus-k*current;
    if(free>12) return 12+(free-12)/(1+k/2);
    return free>=10.8?free:10.8+(free-10.8)/(1+k);
}

int integrate(const Map &map, State &s, const int *rails, double load, double h,
              double *row) {
    const auto before=s.abc();
    double ua=(2.*rails[0]-rails[1]-rails[2])/3.;
    double ub=(rails[1]-rails[2])/sqrt3;
    double v=vmid(s.bus,rails[0]*before[0]+rails[1]*before[1]+rails[2]*before[2],h);
    double r=.3*(1+.00393*s.tw);
    double kw=h/120, kc=h/400, gw=1/.8, ga=1./2, slope=.3*.00393;
    State next=s;
    for(int k=0;k<24;++k) {
        if (!(v>0 && r>0)) return 4;
        int status=step(map,s,next,h,v*ua,v*ub,r,load);
        if (status) return status;
        const auto after=next.abc();
        double amps=0,i2=0;
        for(int j=0;j<3;++j) {
            amps+=rails[j]*(before[j]+after[j])*.5;
            i2+=.5*(before[j]*before[j]+after[j]*after[j]);
        }
        double voltage=vmid(s.bus,amps,h);
        double d11=1+kw*(gw-slope*i2), d22=1+kc*(gw+ga);
        double det=d11*d22-kw*kc*gw*gw, rhs=s.tw+kw*i2*.3;
        double tw=(rhs*d22+kw*gw*s.tc)/det, tc=(d11*s.tc+kc*gw*rhs)/det;
        double resistance=.3+slope*tw;
        if (std::abs(voltage-v)>1.e-10 || std::abs(resistance-r)>1.e-12) {
            v=voltage; r=resistance;
            continue;
        }
        double source=std::max(0.,10.8-voltage), sink=std::max(0.,(voltage-12)/2);
        double loss=resistance*i2, transfer=gw*(tw-tc);
        next.bus=s.bus+h*(source-amps-sink)/80e-6;
        next.tw=s.tw+h*(loss-transfer)/60;
        next.tc=s.tc+h*(transfer-ga*tc)/200;
        if (!(next.bus>0 && next.tw>=-25 && next.tw<=100)) return 5;
        s=next;
        double frame=map.zero+4*s.theta, co=std::cos(frame), si=std::sin(frame);
        // drive.EDGE[5:] in SI units.
        double values[]={after[0],after[1],after[2],v*ua,v*ub,s.bus,amps,source,sink,
                         s.tw+25,s.tc+25,resistance,loss,s.theta,s.w,s.a*co+s.b*si,
                         -s.a*si+s.b*co,s.field.alpha,s.field.beta,s.field.torque,
                         s.field.br,s.field.bt};
        std::copy_n(values,22,row+5);
        return 0;
    }
    return 6;
}
}  // namespace

// Array capacities and shapes are also checked in the Python adapter.
extern "C" int half(const double *coeff,const double *offsets,int packets,double zero,
                    double *state,int index,int n,double load,int size,const double *duration,
                    const double *gate,const double *duty,double *edges,int capacity) {
    if ((n!=1 && n!=2) || (packets!=2 && packets!=3) || size<1 || size>10 ||
        capacity<size*n || index<0) return 7;
    Map map{coeff,offsets,packets,zero};
    State s{state[0],state[1],state[2],state[3],state[4],state[5],state[6],{}};
    if(!map.eval(s.a,s.b,s.theta,s.field)) return 1;
    double elapsed=0, av=0, bv=0;
    for(int j=0;j<size;++j) {
        const double dt=duration[j]/n;
        if (!(dt>0)) return 8;
        const double at=(elapsed+.5*duration[j])/half_tick;
        int cmd[3],blank[3],mask=0,off=0;
        for(int l=0;l<3;++l) {
            cmd[l]=(index%2)?at<duty[l]:at>=1-duty[l];
            blank[l]=int(gate[6*j+l+3]);
            if (gate[6*j+l]!=cmd[l]*(1-blank[l])) return 9;
            mask=2*mask+cmd[l]; off=2*off+blank[l];
        }
        for(int m=0;m<n;++m) {
            auto amps=s.abc();
            int rails[3],bits=0;
            for(int l=0;l<3;++l) {
                rails[l]=(blank[l] && amps[l]!=0)?amps[l]<0:cmd[l];
                bits=bits*2+rails[l];
            }
            double *row=edges+27*(n*j+m);
            row[0]=index*half_tick+elapsed+m*dt+dt;
            row[1]=index;row[2]=mask;row[3]=off;row[4]=bits;
            int status=integrate(map,s,rails,load,dt,row);
            if(status) return status;
            av+=dt*row[8];bv+=dt*row[9];
        }
        elapsed+=duration[j];
    }
    if(std::abs(elapsed-half_tick)>1.e-15) return 10;
    double out[]={s.a,s.b,s.theta,s.w,s.bus,s.tw,s.tc,av/half_tick,bv/half_tick};
    std::copy_n(out,9,state);
    return 0;
}
