// The original half-step solver remains unmodified. A read-only probe takes
// a partial dwell from the last completed edge with the same diode rails.
#include "../hu_paired/dwell.cpp"

extern "C" int capture(const double *coeff,const double *offsets,int packets,double zero,
                       const double *edges,int count,long long target,double load,double *out){
    if(count<=0 || packets!=3 || target<=0) return -1;
    constexpr double unit=half_tick/204800;
    for(int k=0;k<count;++k){
        const double *e=edges+27*k;
        const auto end=std::llround(e[0]/unit);
        if(end<target) continue;
        if(end==target) {
            double v[]={e[5],e[6],e[10],e[18],e[19],e[14],e[15]};
            std::copy_n(v,7,out);
            return k;
        }
        if(k==0) return -2;
        const double *p=e-27;
        const auto left=std::llround(p[0]/unit);
        if(left>=target) return -3;
        Map map{coeff,offsets,packets,zero};
        State s{p[5],(p[5]+2*p[6])/sqrt3,p[18],p[19],p[10],p[14]-25,p[15]-25,{}};
        if(!map.eval(s.a,s.b,s.theta,s.field))return -4;
        const int mask=int(e[4]);
        const int rails[]={(mask>>2)&1,(mask>>1)&1,mask&1};
        double row[27]={};
        int status=integrate(map,s,rails,load,(target-left)*unit,row);
        if(status) return -10-status;
        double v[]={row[5],row[6],row[10],row[18],row[19],row[14],row[15]};
        std::copy_n(v,7,out);
        return k;
    }
    return -5;
}
