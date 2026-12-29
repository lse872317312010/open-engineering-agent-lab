import Std

/- Exact rational identities, after clearing denominators.
   The finite coefficient inequalities are separate Python checks. -/
namespace TrackFFollowup.Yan

-- Eq. (16), mechanical rad/s w and amplitude-invariant dq currents.
theorem power (x q w p r f g l : Rat) :
    let vd := r*x - p*w*f*q
    let vq := r*q + p*w*(l*x+g)
    (3/2:Rat)*(vd*x+vq*q) =
      (3/2:Rat)*r*(x^2+q^2) + w*((3/2:Rat)*p*q*(g+(l-f)*x)) := by
  grind

-- Eq. (20) at constant f and g, with u = -id.
theorem fixedRatio (u q I delta psi : Rat) (hc : I^2 = u^2 + q^2) :
    -delta*u^2 - psi*u + delta*q^2 = delta*(I^2-2*u^2)-psi*u := by
  grind

-- The numerator of the derivative of (f(q)-l)/g(q).
theorem freezeDerivative (a b c d e l q : Rat) :
    (2*a*q+b)*(d*q+e) - d*(a*q^2+b*q+c-l) =
      a*q*(2*e+d*q) + (b*e-d*(c-l)) := by
  grind

-- Homogeneous coordinates for currents -id/I = X/D and iq/I = Y/D.
theorem circle (h k : Rat) :
    (2*h*k)^2 + (h^2-k^2)^2 = (h^2+k^2)^2 := by
  grind

-- Eq. (16) normalized by 3*p*I/2. Multiply by H^3*D^4, where I=P/H.
theorem coefficients (a b c d e l P H X Y D : Rat) :
    Y*( (d*P*Y+e*H*D)*H^2*D^2 +
        P*X*(a*P^2*Y^2+b*P*Y*H*D+(c-l)*H^2*D^2)) =
    e*H^3*Y*D^3 + P*H^2*(d*Y^2*D^2+(c-l)*X*Y*D^2) +
        b*P^2*H*X*Y^2*D + a*P^3*X*Y^3 := by
  grind

end TrackFFollowup.Yan
#print axioms TrackFFollowup.Yan.power
#print axioms TrackFFollowup.Yan.fixedRatio
#print axioms TrackFFollowup.Yan.freezeDerivative
#print axioms TrackFFollowup.Yan.circle
#print axioms TrackFFollowup.Yan.coefficients
