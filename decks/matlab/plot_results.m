% plot_results.m - bar chart of nominal results for the three concepts from data/results.json. GENERATED, NOT RUN IN MATLAB.
R = jsondecode(fileread('../../data/results.json'));
codes = {'A','M','S'};
mm = cellfun(@(c) R.(c).Mmax_11km, codes);  mt = cellfun(@(c) R.(c).MTOW/1000, codes);
subplot(1,2,1); bar(mm); set(gca,'XTickLabel',codes); ylabel('Max Mach at 11 km'); grid on
subplot(1,2,2); bar(mt); set(gca,'XTickLabel',codes); ylabel('MTOW [t]'); grid on
