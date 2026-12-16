function [f,signals,stats] = current_step_demo()
%CURRENT_STEP_DEMO Editable four-panel simulation. No measured data or toolbox.
%   仿真采样率 20 kHz，全窗 51 点，阶跃 10% 至 90% 之间有 7 个样本。
%   [f,signals,stats] = current_step_demo(); export_waveform(f,'step.png','quad');
fs = 20000;
t = (-5:45)'/fs;
x = 1000*t;
u = max(0,t);
zeta = 0.74; wn = 6800; wd = wn*sqrt(1-zeta^2);
initial = 1; target = 5; delta = target-initial;
cmd = initial + delta*(t >= 0);
id = initial + delta*(1-exp(-zeta*wn*u).*(cos(wd*u)+zeta*wn/wd*sin(wd*u)));
did = delta*wn^2/wd*exp(-zeta*wn*u).*sin(wd*u);
% Normalized RL demand and an independent, illustrative q-axis perturbation.
m = abs(0.22*id + 380e-6*did)/(48/sqrt(3));
iq = 0.110*exp(-2500*u).*sin(2*pi*1650*u) + 0.006*sin(2*pi*3700*t);
signals = table(t,cmd,id,m,iq,'VariableNames',{'time_s','command_A','id_A','m','iq_A'});

% Interpolate threshold times for the metrics only. Never add plotted samples.
levels = initial + [0.1 0.9]*delta;
crossing = zeros(1,2);
for k = 1:2
    j = find(id>=levels(k),1);
    crossing(k) = interp1(id(j-1:j),x(j-1:j),levels(k));
end
nEdge = nnz(x>=crossing(1) & x<=crossing(2));
marker = waveform_marker(nEdge,numel(x));
[peak,p] = max(id);
band = 0.02*delta;
last = find(abs(id-target)>band,1,'last');
assert(last<numel(id),'No settling within the example window.');
edge = target + sign(id(last)-target)*band;
ts = interp1(id(last:last+1),x(last:last+1),edge);
stats = struct('rise_us',1000*diff(crossing),'settle_us',ts*1000, ...
    'settle_sample_us',x(last+1)*1000,'overshoot_pct',100*(peak-target)/delta, ...
    'peak_A',peak,'peak_ms',x(p),'modulation_max',max(m), ...
    'abs_iq_max_mA',1000*max(abs(iq)),'sample_rate_Hz',fs, ...
    'edge_samples',nEdge,'window_samples',numel(x));

[~,~,layout] = waveform_style();
f = figure('Color','w','Units','centimeters','Position',[1 1 layout.size_cm.quad(:)'], ...
    'Name','电流环阶跃仿真','NumberTitle','off');
ax = gobjects(1,4);
origins = [.087 .588; .590 .588; .087 .110; .590 .110];
for k = 1:4
    ax(k) = axes(f,'Position',[origins(k,:) .383 .334]);
    hold(ax(k),'on');
end
[c,w,layout] = waveform_style(ax);
traces = {id,id,m,1000*iq};
titles = {'d 轴电流阶跃响应','d 轴电流峰值局部放大','调制比仿真','q 轴电流仿真'};
labels = {'d 轴电流 / A','d 轴电流 / A','调制比 / 无量纲','q 轴电流 / mA'};
corners = {'southeast','northeast'};
for k = 1:4
    a = ax(k);
    visible = true(size(t));
    if k == 2, visible = x>=0.5 & x<=1.45; end
    tx = x(visible);
    y = traces{k}(visible);
    reference = [];
    if k <= 2
        reference = cmd(visible);
        ref = stairs(a,tx,reference,'--','Color',c.reference,'LineWidth',w.reference);
    else
        xline(a,0,':','Color',c.reference,'LineWidth',w.reference,'Layer','bottom');
    end
    h = plot(a,tx,y,'--','Color',c.primary,'LineWidth',w.primary, ...
        'Marker',marker,'MarkerSize',layout.sampling.marker_pt, ...
        'MarkerFaceColor',c.primary,'MarkerEdgeColor','none');
    ylim(a,waveform_limits(y,reference));
    xlim(a,[tx(1) tx(end)] + [-1 1]*500/fs);
    title(a,titles{k}); ylabel(a,labels{k}); xlabel(a,'相对阶跃时间 / ms');
    if k <= 2
        legend(a,[h ref],{'仿真','给定'},'Location',corners{k},'FontName',a.FontName, ...
            'FontSize',8.5,'FontWeight','normal','Box','on','Color','w','TextColor',c.text, ...
            'EdgeColor',c.legend,'LineWidth',w.legend);
    end
end
linkaxes(ax([1 3 4]),'x');
end
