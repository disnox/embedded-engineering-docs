function [f,signals,stats] = current_step_demo()
%CURRENT_STEP_DEMO Synthetic step response for layout review. No test data.
%   [f,signals,stats] = current_step_demo() returns an editable MATLAB figure,
%   the samples and metrics. No Simulink or Control System Toolbox required.
%   These analytic example signals illustrate placement and units only.
fs = 20000;
t = (-5:45)'/fs;
x = 1000*t;
u = max(0,t);
zeta = 0.74; wn = 6800; wd = wn*sqrt(1-zeta^2);
initial = 1; target = 5; delta = target-initial;
cmd = initial + delta*(t >= 0);
id = initial + delta*(1-exp(-zeta*wn*u).*(cos(wd*u)+zeta*wn/wd*sin(wd*u)));
did = delta*wn^2/wd*exp(-zeta*wn*u).*sin(wd*u);
% Illustrative RL voltage demand, normalized to Vdc/sqrt(3). The q-axis
% signal is an independent damped transient with a small sinusoidal ripple.
m = abs(0.22*id + 380e-6*did)/(48/sqrt(3));
iq = 0.110*exp(-2500*u).*sin(2*pi*1650*u) + 0.006*sin(2*pi*3700*t);
signals = table(t,cmd,id,m,iq,'VariableNames',{'time_s','command_A','id_A','m','iq_A'});
levels = initial + [0.1 0.9]*delta;
crossing = zeros(1,2);
for k = 1:2
    j = find(id>=levels(k),1);
    crossing(k) = interp1(id(j-1:j),x(j-1:j),levels(k));
end
[peak,p] = max(id);
band = 0.02*delta;
last = find(abs(id-target)>band,1,'last');
assert(last<numel(id),'No settling within the example window.');
settled = last+1;
% Interpolate the last crossing of the band. Keep the recorded time too.
edge = target + sign(id(last)-target)*band;
ts = interp1(id(last:settled),x(last:settled),edge);
[mMax,pm] = max(m);
[iqMax,pq] = max(abs(iq));
stats = struct('rise_us',1000*diff(crossing),'settle_us',ts*1000, ...
    'settle_sample_us',x(settled)*1000, ...
    'overshoot_pct',100*(peak-target)/delta,'peak_A',peak,'peak_ms',x(p), ...
    'modulation_max',mMax,'abs_iq_max_mA',1000*iqMax);
[c,w] = waveform_style();
f = figure('Color','w','Units','pixels','Position',[60 60 1240 810], ...
    'Name','电流环阶跃响应 · 仿真示例','NumberTitle','off');
font = 'Microsoft YaHei';
if ~any(strcmpi(listfonts,font)), font = get(groot,'defaultAxesFontName'); end
paper = axes(f,'Position',[0 0 1 1],'XLim',[0 1],'YLim',[0 1],'Visible','off');
hold(paper,'on');
label(paper,.022,.961,'电流环阶跃响应',19,c.text,'left',font);
label(paper,.978,.961,sprintf('仿真示例     /     %.1f A  →  %.1f A     /     %.0f kHz',initial,target,fs/1000),12,c.reference,'right',font);
plot(paper,[.022 .978],[.928 .928],'Color',c.axis,'LineWidth',1.1);
ax = gobjects(1,3);
pos = [.083 .590 .59 .303; .083 .350 .59 .177; .083 .099 .59 .177];
for k = 1:3
    ax(k) = axes(f,'Position',pos(k,:),'FontName',font);
    a = ax(k); hold(a,'on'); waveform_style(a);
    xlim(a,[x(1) x(end)]); xticks(a,0:.25:2.25);
    if k < 3, xticklabels(a,{}); end
    xline(a,0,'--','Color',c.guide,'LineWidth',w.guide);
end
linkaxes(ax,'x');
a = ax(1); ylim(a,[.48 5.85]); yticks(a,1:5);
ylabel(a,'d 轴电流 (A)','FontName',font);
h0 = stairs(a,x,cmd,'--','Color',c.reference,'LineWidth',w.reference);
h1 = plot(a,x,id,'Color',c.primary,'LineWidth',w.primary);
plot(a,crossing,levels,'o','MarkerFaceColor','w','MarkerEdgeColor',c.primary,'LineWidth',1.6,'MarkerSize',7);
for k = 1:2
    text(a,crossing(k)+.047,levels(k)-.05,sprintf('%d%%',10+80*(k-1)), ...
        'FontName',font,'FontSize',11,'Color',c.reference,'VerticalAlignment','top');
end
plot(a,[x(p) x(p)],[peak 4.05],'-.','LineWidth',w.guide,'Color',c.event);
plot(a,x(p),peak,'o','MarkerSize',7,'MarkerEdgeColor',c.event,'MarkerFaceColor',c.event);
label(a,x(p)+.05,3.67,sprintf('峰值  %.3f A',peak),12,c.event,'left',font);
label(a,.54,2.46,sprintf('上升时间  %.0f µs',stats.rise_us),13,c.primary,'left',font);
legend(a,[h1 h0],{'反馈','给定'},'FontName',font,'Orientation','horizontal', ...
    'Location','southeast','Box','off','FontSize',12,'TextColor',c.text);
a = ax(2); ylim(a,[0 .25]); yticks(a,0:.05:.25);
ylabel(a,'调制比 m','FontName',font);
plot(a,x,m,'Color',c.primary,'LineWidth',w.primary);
pin(a,x(pm),mMax,c.event);
label(a,x(pm)+.085,mMax,sprintf('峰值  %.3f',mMax),12,c.event,'left',font);
a = ax(3); ylim(a,[-100 100]); yticks(a,-100:50:100);
ylabel(a,'q 轴电流 (mA)','FontName',font);
yline(a,0,'--','LineWidth',w.reference,'Color',c.reference);
plot(a,x,1000*iq,'Color',c.primary,'LineWidth',w.primary);
pin(a,x(pq),1000*iq(pq),c.event);
label(a,x(pq)+.10,74,sprintf('绝对峰值  %.1f mA',1000*iqMax),12,c.event,'left',font);
xlabel(a,'相对阶跃时间 (ms)','FontName',font);
% The independent detail view is deliberately excluded from linkaxes.
zoom = axes(f,'Position',[.755 .623 .221 .211],'FontName',font);
hold(zoom,'on'); waveform_style(zoom);
xlim(zoom,[.45 1.45]); ylim(zoom,[4.84 5.16]);
yticks(zoom,[4.92 5 5.08 5.16]); xticks(zoom,[.5 .75 1 1.25]);
title(zoom,'峰值附近的 d 轴电流 (A)','FontSize',12,'FontName',font,'Color',c.text);
for y = target+[-band band]
    yline(zoom,y,'--','Color',c.reference,'LineWidth',w.reference);
end
plot(zoom,x,id,'-o','MarkerSize',4,'MarkerFaceColor',c.primary,'Color',c.primary,'LineWidth',1.45);
pin(zoom,x(p),peak,c.event);
plot(zoom,x(settled),id(settled),'s','MarkerEdgeColor',c.event,'MarkerFaceColor','w','MarkerSize',7,'LineWidth',1.6);
plot(zoom,[ts ts],[4.97 edge],'-.','LineWidth',w.guide,'Color',c.event);
label(zoom,ts+.035,4.958,sprintf('%.0f µs',stats.settle_us),11,c.event,'left',font);
xlabel(zoom,'相对阶跃时间 (ms)','FontName',font,'FontSize',11);
label(paper,.725,.519,'阶跃指标',14,c.text,'left',font);
plot(paper,[.725 .975],[.497 .497],'Color',c.axis,'LineWidth',1.0);
names = {'上升时间','调节时间（插值）','超调量','调制比峰值','q 轴绝对峰值'};
vals = {sprintf('%.0f µs',stats.rise_us),sprintf('%.0f µs',stats.settle_us), ...
    sprintf('%.2f %%',stats.overshoot_pct),sprintf('%.3f',mMax),sprintf('%.1f mA',1000*iqMax)};
for k = 1:numel(names)
    y = .462-.052*(k-1);
    label(paper,.725,y,names{k},12,c.reference,'left',font,'normal');
    label(paper,.975,y,vals{k},13,c.primary,'right',font);
end
plot(paper,[.725 .975],[.219 .219],'Color',c.guide,'LineWidth',.8);
label(paper,.725,.187,'○  10% 和 90% 的插值交点',11,c.reference,'left',font,'normal');
label(paper,.725,.148,sprintf('□  保持在 ±2%% 带内的首个样本   %.0f µs',stats.settle_sample_us),10.5,c.reference,'left',font,'normal');
label(paper,.725,.109,'调制比满量程为 1，左图显示 0 至 0.25',10.5,c.reference,'left',font,'normal');
end

function label(a,x,y,str,sz,col,anchor,font,weight)
if nargin<9, weight='bold'; end
text(a,x,y,str,'HorizontalAlignment',anchor,'VerticalAlignment','middle', ...
    'Color',col,'FontSize',sz,'FontWeight',weight,'FontName',font,'Interpreter','none');
end

function pin(a,x,y,col)
plot(a,x,y,'o','MarkerFaceColor',col,'MarkerEdgeColor',col,'MarkerSize',6);
end
