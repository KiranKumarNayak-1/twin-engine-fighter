% wing_modal.m  -  cantilever beam FE (bending + torsion with mass coupling), same formulation as src/tef/fem.py.
% GENERATED, NOT RUN IN MATLAB. Usage: wing_modal('beam_props_TEF-A.csv', 20)
% Acceptance: the first frequencies in Hz must match decks/README.md (computed by the Python model).
function f = wing_modal(csvfile, nel)
  T = readmatrix(csvfile);  y = T(:,1);  L = y(end);
  prop = @(col, yy) interp1(y, T(:,col), yy);
  ye = linspace(0, L, nel+1);  nd = 3*(nel+1);  K = zeros(nd);  M = zeros(nd);
  gp = [-sqrt(3/5) 0 sqrt(3/5)];  gw = [5/9 8/9 5/9];
  for e = 1:nel
    y0 = ye(e); y1 = ye(e+1); le = y1 - y0; ke = zeros(6); me = zeros(6);
    for g = 1:3
      xi = 0.5*(gp(g)+1); yy = y0 + xi*le; w = 0.5*gw(g)*le;
      N  = [1-3*xi^2+2*xi^3, le*(xi-2*xi^2+xi^3), 3*xi^2-2*xi^3, le*(-xi^2+xi^3)];
      d2 = [-6+12*xi, le*(-4+6*xi), 6-12*xi, le*(-2+6*xi)] / le^2;
      Nt = [1-xi, xi];  dNt = [-1 1]/le;
      EI = prop(3,yy); GJ = prop(4,yy); mu = prop(5,yy); Ia = prop(6,yy); Sa = prop(7,yy);
      iw = [1 2 4 5]; it = [3 6];
      ke(iw,iw) = ke(iw,iw) + w*EI*(d2'*d2);   ke(it,it) = ke(it,it) + w*GJ*(dNt'*dNt);
      me(iw,iw) = me(iw,iw) + w*mu*(N'*N);     me(it,it) = me(it,it) + w*Ia*(Nt'*Nt);
      C = -w*Sa*(N'*Nt);  me(iw,it) = me(iw,it) + C;  me(it,iw) = me(it,iw) + C';
    end
    s = 3*(e-1)+(1:6);  K(s,s) = K(s,s) + ke;  M(s,s) = M(s,s) + me;
  end
  free = 4:nd;  lam = sort(real(eig(K(free,free), M(free,free))));
  f = sqrt(lam(1:6)) / (2*pi);
end
