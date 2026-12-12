export const T = {
    EN: {
        offline: 'Rule-based analysis (no AI)', offlineSub: 'The AI models were unavailable, so the built-in statistical engine produced this analysis. Numbers are exact and every finding is computed from your data.', runOffline: 'Run without AI', fallbackNote: 'AI unavailable, switched to rule-based analysis automatically',
        uploadTitle: 'Upload your dataset', pickFile: 'Click or drag & drop a CSV / XLSX file', objective: 'Analysis objective (optional)', objectivePh: 'e.g. Which regions drive profit, and why are some orders unprofitable?', suggestQ: 'Suggest questions', runAI: 'Run AI analysis', preview: 'Data preview', colsLabel: 'columns', uploadingF: 'Reading file…', startingF: 'Starting…', whoTitle: 'Who We Are',
        whoText: 'Basrar is an autonomous AI data analyst. It understands your dataset, decides which tools to run, verifies every number, asks your approval before changing data, and explains the results.',
        back: 'Back to Upload', title: 'Basrar Analytics Dashboard', newAnalysis: 'New analysis', themeNames: ['Basrar Signature', 'Midnight Blue & Gold', 'Dark Olive & Orange', 'Obsidian & Purple', 'Baby Pink & Sky'],
        export: 'Export', exporting: 'Generating report…', pdfEn: 'Executive Report (PDF · English)', pdfAr: 'Executive Report (PDF · Arabic)',
        csv: 'Cleaned data (CSV)', auditJson: 'Audit log (JSON)',
        working: 'Agent is working', elapsed: 'Elapsed', steps: 'Reasoning steps', toolCalls: 'Tool calls', guard: 'Unsupported claims caught', reviews: 'Independent reviews', live: 'Live activity',
        recovering: 'recovered from a tool error', rejected: 'claim rejected: agent is correcting itself',
        phaseRun: 'Understanding data, deciding, and running tools', phaseApprove: 'Applying your decisions and continuing', phaseChat: 'Answering from your data',
        needsYou: 'Your approval is needed', needsYouSub: 'The agent never changes your data without your decision. Your original file is never modified.',
        agentSays: 'Agent says', approve: 'Approve', reject: 'Reject', edit: 'Edit', method: 'Method', approveAll: 'Approve all', rejectAll: 'Reject all',
        apply: 'Apply decisions & continue', decideAll: 'Decide on every item to continue', rows: 'Rows', affected: 'affected', sumShift: 'Column totals shift',
        ops: { drop_duplicates: 'Remove duplicate rows', impute: 'Fill missing values', drop_missing_rows: 'Remove rows with missing values', cap_outliers: 'Cap extreme values' },
        opHelp: {
            drop_duplicates: 'Removes exact duplicate rows and keeps the first occurrence.', impute: 'Replaces missing cells with a statistic of the column.',
            drop_missing_rows: 'Deletes every row where this column is empty.', cap_outliers: 'Clips values outside 1.5×IQR to the boundary instead of deleting them.'
        },
        methods: { median: 'Median', mean: 'Mean', mode: 'Most frequent' }, column: 'Column',
        quality: 'Data Understanding & Cleaning', missing: 'Missing values', duplicates: 'Duplicates', outliers: 'Outliers', none: 'none found',
        rowsOriginal: 'Original rows', rowsNow: 'Rows now', audit: 'Audit trail', auto: 'Automatic · safe', byYou: 'Approved by you', byYouEdited: 'Approved by you (edited)', rejectedByYou: 'Rejected by you',
        noChanges: 'No changes applied. Your original data is untouched.', origKept: 'Original file preserved',
        insights: 'Insights', verified: 'Numbers verified', evidence: 'Evidence', recs: 'Recommendations', reasoning: 'Reasoning', caveats: 'Caveats & limitations',
        review: 'Independent review', rvApproved: 'Approved', rvNotes: 'Approved with notes', rvConcern: 'Reviewer concerns remain', rvSkipped: 'Review unavailable',
        backedBy: 'Backed by evidence', viewInsights: 'View business insights', aiAnalysis: 'AI analysis', close: 'Close', exec: 'Executive AI Intelligence',
        chatTitle: 'Ask your data', chatHint: 'Every number in the answers is checked against the analysis results.', placeholder: 'Ask anything about your data…',
        chatOk: 'Numbers verified', chatBad: 'numbers could not be verified', thinking: 'Thinking…',
        sugg: ['Which segment is the most profitable?', 'Forecast the next 6 months', 'What if sales volume drops 10%?', 'Why are some records unprofitable?'],
        noSession: 'No active analysis', noSessionSub: 'Upload a dataset to start.', expired: 'This analysis session has expired (the server was restarted).',
        goUpload: 'Go to upload', noAnalysis: 'No completed analysis yet', runNow: 'Run analysis', retry: 'Retry',
        evTitle: 'Evidence', evTool: 'Computed by', evMore: 'Showing the first rows only', loading: 'Loading…',
        rTitle: 'Executive Performance Report', rSections: ['Executive Summary & Introduction', 'Data Understanding & Schema Analysis', 'Data Quality & Cleaning Log', 'Exploratory Analysis & Patterns', 'Strategic Recommendations', 'Limitations & Caveats'],
        rUnverified: 'Some figures in this report could not be machine-verified against the analysis results.', conf: 'Confidential Executive Document',
    },
    AR: {
        offline: 'تحليل قائم على القواعد (بدون ذكاء اصطناعي)', offlineSub: 'نماذج الذكاء الاصطناعي غير متاحة حاليًا، فأنتج المحرك الإحصائي المدمج هذا التحليل. الأرقام دقيقة وكل نتيجة محسوبة من بياناتك.', runOffline: 'تشغيل بدون ذكاء اصطناعي', fallbackNote: 'الذكاء الاصطناعي غير متاح، فتم التحويل تلقائيًا إلى التحليل القائم على القواعد',
        uploadTitle: 'ارفع مجموعة بياناتك', pickFile: 'انقر أو اسحب ملف CSV / XLSX', objective: 'هدف التحليل (اختياري)', objectivePh: 'مثال: أي المناطق تقود الربح ولماذا بعض الطلبات غير مربحة؟', suggestQ: 'اقترح أسئلة', runAI: 'تشغيل التحليل الذكي', preview: 'معاينة البيانات', colsLabel: 'عمود', uploadingF: 'جاري قراءة الملف…', startingF: 'جاري البدء…', whoTitle: 'من نحن',
        whoText: 'بصرار محلل بيانات ذكي مستقل. يفهم بياناتك، ويقرر الأدوات المناسبة، ويتحقق من كل رقم، ويطلب موافقتك قبل أي تعديل، ثم يشرح النتائج.',
        back: 'الرجوع للرفع', title: 'لوحة تحليلات بصرار', newAnalysis: 'تحليل جديد', themeNames: ['هوية بصرار', 'أزرق ليلي وذهبي', 'زيتوني داكن وبرتقالي', 'أسود وأرجواني', 'وردي وسماوي'],
        export: 'تصدير', exporting: 'جاري إنشاء التقرير…', pdfEn: 'التقرير التنفيذي (PDF · إنجليزي)', pdfAr: 'التقرير التنفيذي (PDF · عربي)',
        csv: 'البيانات النظيفة (CSV)', auditJson: 'سجل التعديلات (JSON)',
        working: 'الوكيل يعمل الآن', elapsed: 'المدة', steps: 'خطوات التفكير', toolCalls: 'استدعاءات الأدوات', guard: 'ادعاءات غير مثبتة تم رفضها', reviews: 'مراجعات مستقلة', live: 'النشاط المباشر',
        recovering: 'تعافى من خطأ في أداة', rejected: 'تم رفض ادعاء، والوكيل يصحح نفسه',
        phaseRun: 'فهم البيانات واتخاذ القرارات وتشغيل الأدوات', phaseApprove: 'تطبيق قراراتك ومتابعة التحليل', phaseChat: 'الإجابة من بياناتك',
        needsYou: 'يحتاج الوكيل موافقتك', needsYouSub: 'الوكيل لا يغيّر بياناتك أبدًا دون قرارك، وملفك الأصلي لا يُعدَّل مطلقًا.',
        agentSays: 'يقول الوكيل', approve: 'موافقة', reject: 'رفض', edit: 'تعديل', method: 'الطريقة', approveAll: 'موافقة على الكل', rejectAll: 'رفض الكل',
        apply: 'تطبيق القرارات والمتابعة', decideAll: 'اتخذ قرارًا لكل عنصر للمتابعة', rows: 'الصفوف', affected: 'متأثر', sumShift: 'تغيّر مجاميع الأعمدة',
        ops: { drop_duplicates: 'حذف الصفوف المكررة', impute: 'تعبئة القيم المفقودة', drop_missing_rows: 'حذف الصفوف ذات القيم المفقودة', cap_outliers: 'تقييد القيم المتطرفة' },
        opHelp: {
            drop_duplicates: 'يحذف الصفوف المكررة تمامًا ويُبقي أول ظهور.', impute: 'يستبدل الخلايا الفارغة بإحصائية من العمود.',
            drop_missing_rows: 'يحذف كل صف يكون هذا العمود فيه فارغًا.', cap_outliers: 'يقصّ القيم خارج 1.5×IQR إلى الحد بدل حذفها.'
        },
        methods: { median: 'الوسيط', mean: 'المتوسط', mode: 'الأكثر تكرارًا' }, column: 'العمود',
        quality: 'فهم البيانات وتنظيفها', missing: 'القيم المفقودة', duplicates: 'السجلات المكررة', outliers: 'القيم الشاذة', none: 'لا يوجد',
        rowsOriginal: 'الصفوف الأصلية', rowsNow: 'الصفوف الآن', audit: 'سجل التعديلات', auto: 'تلقائي · آمن', byYou: 'وافقت عليه', byYouEdited: 'وافقت عليه (بعد تعديل)', rejectedByYou: 'رفضته',
        noChanges: 'لم يُطبَّق أي تعديل. بياناتك الأصلية سليمة.', origKept: 'الملف الأصلي محفوظ',
        insights: 'الرؤى', verified: 'الأرقام موثّقة', evidence: 'الدليل', recs: 'التوصيات', reasoning: 'السبب المنطقي', caveats: 'تنبيهات وحدود التحليل',
        review: 'مراجعة مستقلة', rvApproved: 'معتمد', rvNotes: 'معتمد مع ملاحظات', rvConcern: 'ما زالت هناك ملاحظات من المراجع', rvSkipped: 'المراجعة غير متاحة',
        backedBy: 'مدعوم بالدليل', viewInsights: 'عرض رؤى الأعمال', aiAnalysis: 'تحليل الذكاء الاصطناعي', close: 'إغلاق', exec: 'الذكاء الاصطناعي التنفيذي',
        chatTitle: 'اسأل بياناتك', chatHint: 'كل رقم في الإجابات يُفحص مقابل نتائج التحليل.', placeholder: 'اسأل أي شيء عن بياناتك…',
        chatOk: 'الأرقام موثّقة', chatBad: 'أرقام تعذّر التحقق منها', thinking: 'يفكّر…',
        sugg: ['أي شريحة هي الأكثر ربحية؟', 'توقّع الأشهر الستة القادمة', 'ماذا لو انخفض حجم المبيعات 10%؟', 'لماذا بعض السجلات غير مربحة؟'],
        noSession: 'لا يوجد تحليل نشط', noSessionSub: 'ارفع مجموعة بيانات للبدء.', expired: 'انتهت جلسة التحليل (أُعيد تشغيل الخادم).',
        goUpload: 'الذهاب للرفع', noAnalysis: 'لا يوجد تحليل مكتمل بعد', runNow: 'تشغيل التحليل', retry: 'إعادة المحاولة',
        evTitle: 'الدليل', evTool: 'حُسب بواسطة', evMore: 'تُعرض الصفوف الأولى فقط', loading: 'جاري التحميل…',
        rTitle: 'التقرير التنفيذي للأداء', rSections: ['الملخص التنفيذي والمقدمة', 'فهم البيانات وتحليل البنية', 'جودة البيانات وسجل التنظيف', 'التحليل الاستكشافي والأنماط', 'التوصيات الاستراتيجية', 'القيود والتنبيهات'],
        rUnverified: 'تعذّر التحقق آليًا من بعض الأرقام في هذا التقرير مقابل نتائج التحليل.', conf: 'وثيقة تنفيذية سرية',
    },
};

export const TOOL_LABELS = {
    EN: {
        profile_dataset: 'Profiling columns & types', detect_issues: 'Scanning data quality', inspect_rows: 'Investigating suspicious rows', propose_cleaning: 'Deciding on cleaning',
        verify_cleaning: 'Verifying data integrity', kpi: 'Computing KPI', aggregate: 'Aggregating', correlations: 'Finding correlations', distribution: 'Checking distribution',
        forecast: 'Forecasting with backtest', what_if: 'Running what-if', calc: 'Calculating derived metric', create_chart: 'Building chart', submit_findings: 'Submitting findings for verification'
    },
    AR: {
        profile_dataset: 'فحص الأعمدة والأنواع', detect_issues: 'فحص جودة البيانات', inspect_rows: 'التحقيق في السجلات المشبوهة', propose_cleaning: 'اتخاذ قرار التنظيف',
        verify_cleaning: 'التحقق من سلامة البيانات', kpi: 'حساب مؤشر', aggregate: 'التجميع', correlations: 'البحث عن الارتباطات', distribution: 'فحص التوزيع',
        forecast: 'التنبؤ مع اختبار رجعي', what_if: 'تشغيل سيناريو ماذا لو', calc: 'حساب مؤشر مشتق', create_chart: 'بناء رسم بياني', submit_findings: 'إرسال النتائج للتحقق'
    },
};
Object.assign(T.EN, {
    fileTooBig: (mb) => `File is larger than the ${mb}MB limit.`, badFormat: 'Unsupported format. Use CSV or XLSX.',
    limitGuest: (used, allowed, h) => `Guest session: ${used} of ${allowed} analyses used. Files are deleted after ${h} hours and there is no saved history.`,
    limitUser: (d) => `Your analyses are saved for ${d} days. You can reopen them from History and delete any of them at any time.`,
    createAccount: 'Create a free account to keep your history', limitReached: 'You have used all guest analyses.', privacyNote: 'Your original file is stored unmodified and only you can open it.',
});
Object.assign(T.AR, {
    fileTooBig: (mb) => `حجم الملف أكبر من الحد المسموح (${mb} ميجابايت).`, badFormat: 'الصيغة غير مدعومة. استخدم CSV أو XLSX.',
    limitGuest: (used, allowed, h) => `جلسة ضيف: استُخدم ${used} من ${allowed} تحاليل. تُحذف الملفات بعد ${h} ساعة ولا يوجد سجل محفوظ.`,
    limitUser: (d) => `تُحفظ تحليلاتك ${d} يومًا. يمكنك إعادة فتحها من السجل وحذف أي منها في أي وقت.`,
    createAccount: 'أنشئ حسابًا مجانيًا للاحتفاظ بسجلك', limitReached: 'استخدمت جميع تحاليل الضيف.', privacyNote: 'يُحفظ ملفك الأصلي دون تعديل ولا يستطيع فتحه غيرك.',
});

Object.assign(T.EN, {
    qMetric: 'Metric', qBefore: 'Before cleaning', qAfter: 'After cleaning', qRows: 'Rows', qDupRows: 'Duplicate rows', qMissingOf: (c) => `Missing values: ${c}`,
    qFlagged: 'Flagged for review (not changed)', qClear: 'No missing values or duplicates remain.', qNoIssues: 'No quality problems were found in this file.',
    flagTypes: { extreme_outliers: 'extreme values', outliers_iqr: 'unusual values', negative_values: 'negative values' },
    confHigh: 'High-confidence findings', confHighSub: 'Direct calculations on your data.', confLimited: 'Important, with limitations', confLimitedSub: 'Worth acting on carefully: each one states what limits it.',
    confExploratory: 'Exploratory observations', confExploratorySub: 'Patterns worth investigating. They do not prove cause and effect.',
    tierHigh: 'High confidence', tierLimited: 'With limitations', tierExploratory: 'Exploratory', limitations: 'Limitations', interpretation: 'What it means', action: 'Suggested next step',
    notPossible: 'Analyses not performed', notPossibleSub: 'These analyses need data this file does not contain. Nothing was estimated or invented.',
    staleBanner: 'The latest run did not finish. You are seeing your last completed analysis.', restoreUnverified: 'Restored from an earlier version; integrity checks were not available for this analysis.',
    rerun: 'Re-run analysis', rerunAI: 'Re-run with AI', rerunLocal: 'Re-run without AI', rerunHint: 'Use after you change data or want a fresh analysis.',
    chatLocal: 'Computed locally from your data', chatSources: 'Sources', chatFail: 'I could not answer that right now. Please try again.',
    guardCaught: (n) => `${n} unsupported claim${n === 1 ? '' : 's'} rejected`, provenance: 'Data fingerprint', coverage: 'What was analysed',
    suggDim: (d, m) => `Which ${d} has the highest ${m}?`, suggTrend: (m) => `How did ${m} change over time?`, suggQuality: 'Are there outliers or missing values?', suggAction: 'What should I do first?', suggCorr: (m) => `What is ${m} related to?`,
    awaiting: 'This analysis is waiting for your approval.', mode: 'Analysis mode', modeAI: 'AI-assisted', modeLocal: 'Rule-based (no AI)',
});
Object.assign(T.AR, {
    qMetric: 'المؤشر', qBefore: 'قبل التنظيف', qAfter: 'بعد التنظيف', qRows: 'الصفوف', qDupRows: 'الصفوف المكررة', qMissingOf: (c) => `قيم مفقودة: ${c}`,
    qFlagged: 'مُعلَّمة للمراجعة (لم تُعدَّل)', qClear: 'لا توجد قيم مفقودة أو مكررة متبقية.', qNoIssues: 'لم تُرصد مشكلات جودة في هذا الملف.',
    flagTypes: { extreme_outliers: 'قيم متطرفة جدًا', outliers_iqr: 'قيم غير معتادة', negative_values: 'قيم سالبة' },
    confHigh: 'نتائج عالية الثقة', confHighSub: 'حسابات مباشرة على بياناتك.', confLimited: 'مهمة مع وجود قيود', confLimitedSub: 'تستحق العمل بحذر: كل نتيجة تذكر ما يحدّ منها.',
    confExploratory: 'ملاحظات استكشافية', confExploratorySub: 'أنماط تستحق التحقق. هي لا تثبت السبب والنتيجة.',
    tierHigh: 'ثقة عالية', tierLimited: 'مع قيود', tierExploratory: 'استكشافي', limitations: 'القيود', interpretation: 'ماذا تعني', action: 'الخطوة المقترحة',
    notPossible: 'تحليلات لم تُنفَّذ', notPossibleSub: 'هذه التحليلات تحتاج بيانات لا يحتويها هذا الملف. لم يُقدَّر أو يُختلق أي شيء.',
    staleBanner: 'لم يكتمل آخر تشغيل. ما تراه هو آخر تحليل مكتمل.', restoreUnverified: 'استُعيد من نسخة أقدم؛ لم تتوفر فحوص السلامة لهذا التحليل.',
    rerun: 'إعادة التحليل', rerunAI: 'إعادة بالذكاء الاصطناعي', rerunLocal: 'إعادة بدون ذكاء اصطناعي', rerunHint: 'استخدمها بعد تغيير البيانات أو عند الرغبة في تحليل جديد.',
    chatLocal: 'محسوب محليًا من بياناتك', chatSources: 'المصادر', chatFail: 'تعذّرت الإجابة الآن. حاول مرة أخرى.',
    guardCaught: (n) => `رُفض ${n} ادعاء غير مدعوم`, provenance: 'بصمة البيانات', coverage: 'ما جرى تحليله',
    suggDim: (d, m) => `أي ${d} لديه أعلى ${m}؟`, suggTrend: (m) => `كيف تغير ${m} عبر الزمن؟`, suggQuality: 'هل توجد قيم شاذة أو مفقودة؟', suggAction: 'ماذا أفعل أولًا؟', suggCorr: (m) => `بماذا يرتبط ${m}؟`,
    awaiting: 'هذا التحليل بانتظار موافقتك.', mode: 'وضع التحليل', modeAI: 'بمساعدة الذكاء الاصطناعي', modeLocal: 'قائم على القواعد (بدون ذكاء اصطناعي)',
});

Object.assign(T.EN, { deleteAnalysis: 'Delete', confirmDelete: 'Delete this analysis permanently?', deleteYes: 'Delete', deleteNo: 'Cancel' });
Object.assign(T.AR, { deleteAnalysis: 'حذف', confirmDelete: 'حذف هذا التحليل نهائيًا؟', deleteYes: 'حذف', deleteNo: 'إلغاء' });

Object.assign(T.EN, { langMismatch: 'This analysis was written in Arabic. Re-run it to read the findings in English; your cleaned data is reused.', rerunInLang: 'Re-run in English' });
Object.assign(T.AR, { langMismatch: 'كُتب هذا التحليل بالإنجليزية. أعد تشغيله لقراءة النتائج بالعربية؛ وتُعاد استخدام بياناتك المنظفة.', rerunInLang: 'إعادة التشغيل بالعربية' });
