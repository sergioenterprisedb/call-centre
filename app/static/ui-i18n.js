// Interface labels in the language of the cluster (es, fr, it, ar = Modern Standard Arabic, dr = Darija).
// Every text node and placeholder/title of the page whose whole text equals an English key below is replaced, also
// when the app renders it later (a MutationObserver watches the page). Anything without an entry stays English.
(function () {
  const LANGS = ["es", "fr", "it", "ar", "dr"];
  // [English, es, fr, it, ar, dr]
  const ROWS = [
    // menus
    ["Cluster", "Clúster", "Cluster", "Cluster", "العنقود", "الكلستر"],
    ["Payments & collections", "Pagos y cobros", "Paiements et encaissements", "Pagamenti e incassi", "المدفوعات والتحصيلات", "الخلاصات والتحصيلات"],
    ["Call centre", "Centro de llamadas", "Centre d'appels", "Call center", "مركز الاتصال", "مركز الاتصال"],
    ["Resolution table", "Tabla de resoluciones", "Table de résolutions", "Tabella delle risoluzioni", "جدول الحلول", "جدول الحلول"],
    ["Monitoring", "Monitorización", "Supervision", "Monitoraggio", "المراقبة", "المراقبة"],
    ["Security (TDE)", "Seguridad (TDE)", "Sécurité (TDE)", "Sicurezza (TDE)", "الأمان (TDE)", "الأمان (TDE)"],
    ["Patching", "Parcheo", "Correctifs", "Patching", "التحديثات", "التحديثات"],
    ["SQL & PGD commands", "SQL y comandos PGD", "SQL et commandes PGD", "SQL e comandi PGD", "SQL وأوامر PGD", "SQL وأوامر PGD"],
    ["Chatbot", "Chatbot", "Chatbot", "Chatbot", "روبوت الدردشة", "الشات بوت"],
    ["Use cases", "Casos de uso", "Cas d'usage", "Casi d'uso", "حالات الاستخدام", "حالات الاستخدام"],
    ["AIDB commands", "Comandos AIDB", "Commandes AIDB", "Comandi AIDB", "أوامر AIDB", "أوامر AIDB"],
    // header
    ["The application is running at", "La aplicación se ejecuta en", "L'application s'exécute à", "L'applicazione è in esecuzione a", "التطبيق يعمل في", "التطبيق خدام فـ"],
    ["Change country", "Cambiar país", "Changer de pays", "Cambia paese", "تغيير البلد", "بدّل البلاد"],
    ["Maximize ⤢", "Maximizar ⤢", "Agrandir ⤢", "Ingrandisci ⤢", "تكبير ⤢", "كبّر ⤢"],
    ["Close ✕", "Cerrar ✕", "Fermer ✕", "Chiudi ✕", "إغلاق ✕", "سد ✕"],
    ["Zoom in", "Acercar", "Zoom avant", "Ingrandisci", "تكبير", "كبّر"],
    ["Zoom out", "Alejar", "Zoom arrière", "Riduci", "تصغير", "صغّر"],
    ["Reset zoom", "Restablecer zoom", "Réinitialiser le zoom", "Reimposta zoom", "إعادة ضبط التكبير", "رجّع الزوم"],
    // cluster
    ["Bank sites & replication", "Sedes del banco y replicación", "Sites bancaires et réplication", "Sedi della banca e replica", "مواقع البنك والتكرار", "فروع البنك والنسخ"],
    ["bidirectional replication", "replicación bidireccional", "réplication bidirectionnelle", "replica bidirezionale", "تكرار ثنائي الاتجاه", "نسخ فالاتجاهين"],
    ["link down", "enlace caído", "lien coupé", "collegamento interrotto", "الرابط متوقف", "الرابط طاح"],
    ["application connection", "conexión de la aplicación", "connexion de l'application", "connessione dell'applicazione", "اتصال التطبيق", "كونيكسيون التطبيق"],
    ["all sites in sync", "todas las sedes sincronizadas", "tous les sites synchronisés", "tutte le sedi sincronizzate", "كل المواقع متزامنة", "كاع المواقع متزامنين"],
    ["converging…", "convergiendo…", "convergence…", "convergenza…", "جارٍ التزامن…", "كيتزامنو…"],
    ["Application availability", "Disponibilidad de la aplicación", "Disponibilité de l'application", "Disponibilità dell'applicazione", "توفر التطبيق", "توفر التطبيق"],
    ["writes served", "escrituras atendidas", "écritures servies", "scritture servite", "عمليات كتابة منفذة", "كتابات تنفذات"],
    ["serving node now", "nodo activo ahora", "nœud actif maintenant", "nodo attivo ora", "العقدة الحالية", "النود الحالي"],
    ["site failovers", "conmutaciones de sede", "bascules de site", "failover di sede", "تحويلات المواقع", "تبديلات المواقع"],
    ["failed requests", "solicitudes fallidas", "requêtes en échec", "richieste fallite", "طلبات فاشلة", "طلبات فاشلة"],
    ["One write per second through the same failover path as the payments app. Stop a node and watch it keep going.",
     "Una escritura por segundo por el mismo camino de conmutación que la app de pagos. Detén un nodo y mira cómo sigue.",
     "Une écriture par seconde par le même chemin de bascule que l'application de paiements. Arrêtez un nœud et regardez-la continuer.",
     "Una scrittura al secondo sullo stesso percorso di failover dell'app dei pagamenti. Ferma un nodo e guarda che continua.",
     "عملية كتابة واحدة كل ثانية عبر مسار التحويل نفسه الذي يستخدمه تطبيق المدفوعات. أوقف عقدة وشاهده يستمر.",
     "كتابة وحدة فكل ثانية من نفس طريق التبديل ديال تطبيق الخلاصات. وقّف شي نود وشوفو كيكمل."],
    ["Bank sites", "Sedes del banco", "Sites bancaires", "Sedi della banca", "مواقع البنك", "فروع البنك"],
    ["each site is one PGD node, encrypted at rest", "cada sede es un nodo PGD, cifrado en reposo", "chaque site est un nœud PGD, chiffré au repos",
     "ogni sede è un nodo PGD, cifrato a riposo", "كل موقع هو عقدة PGD مشفرة أثناء التخزين", "كل فرع هو نود PGD مشفر فالتخزين"],
    ["Add or remove a site", "Añadir o quitar una sede", "Ajouter ou retirer un site", "Aggiungi o rimuovi una sede", "إضافة موقع أو إزالته", "زيد ولا حيّد فرع"],
    ["Add node", "Añadir nodo", "Ajouter un nœud", "Aggiungi nodo", "إضافة عقدة", "زيد نود"],
    ["Remove node", "Quitar nodo", "Retirer le nœud", "Rimuovi nodo", "إزالة العقدة", "حيّد النود"],
    ["Online", "En línea", "En ligne", "Online", "متصل", "خدام"],
    ["Stopped", "Detenido", "Arrêté", "Fermo", "متوقف", "موقّف"],
    ["Starting", "Iniciando", "Démarrage", "Avvio", "جارٍ التشغيل", "كيبدا"],
    ["Stop node", "Detener nodo", "Arrêter le nœud", "Ferma nodo", "إيقاف العقدة", "وقّف النود"],
    ["Start node", "Iniciar nodo", "Démarrer le nœud", "Avvia nodo", "تشغيل العقدة", "شعّل النود"],
    ["Node", "Nodo", "Nœud", "Nodo", "العقدة", "النود"],
    ["Payments", "Pagos", "Paiements", "Pagamenti", "المدفوعات", "الخلاصات"],
    ["encrypted", "cifrado", "chiffré", "cifrato", "مشفر", "مشفر"],
    ["off", "desactivado", "désactivé", "disattivo", "معطل", "موقف"],
    // payments
    ["Date", "Fecha", "Date", "Data", "التاريخ", "التاريخ"],
    ["Type", "Tipo", "Type", "Tipo", "النوع", "النوع"],
    ["Customer", "Cliente", "Client", "Cliente", "العميل", "الكليان"],
    ["Counterparty", "Contraparte", "Contrepartie", "Controparte", "الطرف المقابل", "الطرف الآخر"],
    ["Amount", "Importe", "Montant", "Importo", "المبلغ", "المبلغ"],
    ["Status", "Estado", "Statut", "Stato", "الحالة", "الحالة"],
    ["Reference", "Referencia", "Référence", "Riferimento", "المرجع", "المرجع"],
    ["Updated via", "Actualizado por", "Mis à jour via", "Aggiornato da", "تم التحديث عبر", "تحدّث عبر"],
    ["+ New payment", "+ Nuevo pago", "+ Nouveau paiement", "+ Nuovo pagamento", "+ دفعة جديدة", "+ خلاص جديد"],
    ["All sites", "Todas las sedes", "Tous les sites", "Tutte le sedi", "كل المواقع", "كاع المواقع"],
    ["All types", "Todos los tipos", "Tous les types", "Tutti i tipi", "كل الأنواع", "كاع الأنواع"],
    ["All statuses", "Todos los estados", "Tous les statuts", "Tutti gli stati", "كل الحالات", "كاع الحالات"],
    ["Transfer", "Transferencia", "Virement", "Bonifico", "تحويل", "تحويل"],
    ["Supplier payment", "Pago a proveedor", "Paiement fournisseur", "Pagamento fornitore", "دفعة مورّد", "خلاص المورد"],
    ["Payroll", "Nóminas", "Paie", "Stipendi", "الرواتب", "الأجور"],
    ["Collection", "Cobro", "Encaissement", "Incasso", "تحصيل", "تحصيل"],
    ["Direct debit", "Domiciliación", "Prélèvement", "Addebito diretto", "خصم مباشر", "خصم مباشر"],
    ["pending", "pendiente", "en attente", "in sospeso", "قيد المعالجة", "فالانتظار"],
    ["executed", "ejecutado", "exécuté", "eseguito", "منفذ", "تنفذ"],
    ["failed", "fallido", "échoué", "fallito", "فاشل", "فشل"],
    ["returned", "devuelto", "retourné", "restituito", "مُرجَع", "رجع"],
    ["rejected", "rechazado", "rejeté", "respinto", "مرفوض", "تّرفض"],
    ["open", "abierta", "ouverte", "aperta", "مفتوحة", "مفتوحة"],
    ["resolved", "resuelta", "résolue", "risolta", "محلولة", "تحلات"],
    ["escalated", "escalada", "escaladée", "escalata", "مُصعَّدة", "تصعدات"],
    ["all", "todas", "toutes", "tutte", "الكل", "كاع"],
    ["applied", "aplicada", "appliquée", "applicata", "مطبّق", "تطبق"],
    ["proposed", "propuesta", "proposée", "proposta", "مقترح", "مقترح"],
    ["active", "activo", "actif", "attivo", "نشط", "خدام"],
    ["revoked", "revocado", "révoqué", "revocato", "ملغى", "تلغى"],
    ["Search customer, counterparty or reference…", "Buscar cliente, contraparte o referencia…", "Rechercher client, contrepartie ou référence…",
     "Cerca cliente, controparte o riferimento…", "ابحث عن عميل أو طرف مقابل أو مرجع…", "قلب على كليان، طرف أو مرجع…"],
    // call centre
    ["Customer issues", "Incidencias de clientes", "Demandes des clients", "Segnalazioni dei clienti", "شكاوى العملاء", "مشاكل الكليان"],
    ["phone calls and chats", "llamadas y chats", "appels et chats", "telefonate e chat", "مكالمات ومحادثات", "مكالمات وشاتات"],
    ["+ Log a call or chat", "+ Registrar llamada o chat", "+ Enregistrer un appel ou un chat", "+ Registra chiamata o chat", "+ تسجيل مكالمة أو محادثة", "+ سجل مكالمة ولا شات"],
    ["Choose an issue, or log a new one.", "Elige una incidencia o registra una nueva.", "Choisissez une demande ou enregistrez-en une nouvelle.",
     "Scegli una segnalazione o registrane una nuova.", "اختر شكوى أو سجّل واحدة جديدة.", "ختار مشكل ولا سجل واحد جديد."],
    ["Nothing here.", "Nada por aquí.", "Rien ici.", "Niente qui.", "لا شيء هنا.", "والو هنا."],
    ["AI proposal", "Propuesta de IA", "Proposition de l'IA", "Proposta dell'IA", "اقتراح الذكاء الاصطناعي", "اقتراح الذكاء الاصطناعي"],
    ["Add", "Añadir", "Ajouter", "Aggiungi", "إضافة", "زيد"],
    ["Close manually", "Cerrar manualmente", "Clôturer manuellement", "Chiudi manualmente", "إغلاق يدوي", "سد يدويا"],
    ["Approve and send", "Aprobar y enviar", "Approuver et envoyer", "Approva e invia", "موافقة وإرسال", "وافق وصيفط"],
    ["Reject", "Rechazar", "Rejeter", "Rifiuta", "رفض", "رفض"],
    ["needs your approval", "requiere tu aprobación", "attend votre approbation", "richiede la tua approvazione", "بانتظار موافقتك", "كتسنى الموافقة ديالك"],
    ["Log a call or chat", "Registrar llamada o chat", "Enregistrer un appel ou un chat", "Registra chiamata o chat", "تسجيل مكالمة أو محادثة", "سجل مكالمة ولا شات"],
    ["Channel", "Canal", "Canal", "Canale", "القناة", "القناة"],
    ["Payment concerned", "Pago afectado", "Paiement concerné", "Pagamento interessato", "الدفعة المعنية", "الخلاص المعني"],
    ["Subject", "Asunto", "Objet", "Oggetto", "الموضوع", "الموضوع"],
    ["What the customer says (for a call: your notes)", "Lo que dice el cliente (en una llamada: tus notas)", "Ce que dit le client (pour un appel : vos notes)",
     "Cosa dice il cliente (per una chiamata: le tue note)", "ما يقوله العميل (في المكالمة: ملاحظاتك)", "شنو كيقول الكليان (فالمكالمة: الملاحظات ديالك)"],
    ["Close", "Cerrar", "Fermer", "Chiudi", "إغلاق", "سد"],
    ["Create", "Crear", "Créer", "Crea", "إنشاء", "صاوب"],
    ["Cancel", "Cancelar", "Annuler", "Annulla", "إلغاء", "إلغاء"],
    ["New payment or collection", "Nuevo pago o cobro", "Nouveau paiement ou encaissement", "Nuovo pagamento o incasso", "دفعة أو تحصيل جديد", "خلاص ولا تحصيل جديد"],
    ["Account", "Cuenta", "Compte", "Conto", "الحساب", "الحساب"],
    ["Submit", "Enviar", "Envoyer", "Invia", "إرسال", "صيفط"],
    ["Beneficiary / debtor / creditor", "Beneficiario / deudor / acreedor", "Bénéficiaire / débiteur / créancier", "Beneficiario / debitore / creditore", "المستفيد / المدين / الدائن", "المستفيد / المدين / الدائن"],
    ["No payment linked", "Sin pago vinculado", "Aucun paiement lié", "Nessun pagamento collegato", "لا توجد دفعة مرتبطة", "ماكاين حتى خلاص مرتبط"],
    ["📞 Phone call", "📞 Llamada", "📞 Appel téléphonique", "📞 Telefonata", "📞 مكالمة هاتفية", "📞 مكالمة"],
    ["💬 Chat", "💬 Chat", "💬 Chat", "💬 Chat", "💬 محادثة", "💬 شات"],
    ["✨ Suggest a resolution (AI)", "✨ Sugerir una resolución (IA)", "✨ Suggérer une résolution (IA)", "✨ Suggerisci una risoluzione (IA)", "✨ اقتراح حل (ذكاء اصطناعي)", "✨ اقترح حل (ذكاء اصطناعي)"],
    ["customer", "cliente", "client", "cliente", "العميل", "الكليان"],
    ["agent", "agente", "agent", "agente", "الوكيل", "الموظف"],
    ["Add a message", "Añadir un mensaje", "Ajouter un message", "Aggiungi un messaggio", "إضافة رسالة", "زيد شي ميساج"],
    ["Your name (required to approve)", "Tu nombre (obligatorio para aprobar)", "Votre nom (obligatoire pour approuver)", "Il tuo nome (obbligatorio per approvare)", "اسمك (مطلوب للموافقة)", "السمية ديالك (ضرورية باش توافق)"],
    // resolution table
    ["Issue resolution table", "Tabla de resolución de incidencias", "Table de résolution des demandes", "Tabella di risoluzione delle segnalazioni", "جدول حلول الشكاوى", "جدول حلول المشاكل"],
    ["the only source the AI may suggest from", "la única fuente de la que la IA puede sugerir", "la seule source que l'IA peut utiliser", "l'unica fonte da cui l'IA può suggerire", "المصدر الوحيد الذي يقترح منه الذكاء الاصطناعي", "المصدر الوحيد لي الذكاء الاصطناعي كيقترح منو"],
    ["Every row is an AIDB knowledge-base entry (pgvector): a new row is embedded automatically. Actions run only after an agent approves a suggestion.",
     "Cada fila es una entrada de la base de conocimiento AIDB (pgvector): una fila nueva se vectoriza sola. Las acciones solo se ejecutan cuando un agente aprueba una sugerencia.",
     "Chaque ligne est une entrée de la base de connaissances AIDB (pgvector) : une nouvelle ligne est vectorisée automatiquement. Les actions ne s'exécutent qu'après l'approbation d'un agent.",
     "Ogni riga è una voce della knowledge base AIDB (pgvector): una nuova riga viene vettorializzata automaticamente. Le azioni partono solo dopo l'approvazione di un operatore.",
     "كل سطر هو مدخل في قاعدة معرفة AIDB (pgvector): يتم تحويل السطر الجديد إلى متجه تلقائياً. لا تُنفذ الإجراءات إلا بعد موافقة موظف على الاقتراح.",
     "كل سطر هو مدخل فقاعدة المعرفة ديال AIDB (pgvector): السطر الجديد كيتحول لوحدو لمتجه. الإجراءات ما كيتنفذوش حتى يوافق الموظف على الاقتراح."],
    ["Category", "Categoría", "Catégorie", "Categoria", "الفئة", "الفئة"],
    ["Symptom", "Síntoma", "Symptôme", "Sintomo", "العَرَض", "المشكل"],
    ["Resolution", "Resolución", "Résolution", "Risoluzione", "الحل", "الحل"],
    ["Action", "Acción", "Action", "Azione", "الإجراء", "الإجراء"],
    ["Active", "Activa", "Active", "Attiva", "نشطة", "خدامة"],
    ["Add a resolution", "Añadir una resolución", "Ajouter une résolution", "Aggiungi una risoluzione", "إضافة حل", "زيد حل"],
    ["Try the retrieval", "Probar la recuperación", "Essayer la recherche", "Prova il recupero", "جرّب الاسترجاع", "جرب البحث"],
    ["Search the knowledge base", "Buscar en la base de conocimiento", "Rechercher dans la base de connaissances", "Cerca nella knowledge base", "ابحث في قاعدة المعرفة", "قلب فقاعدة المعرفة"],
    ["No match.", "Sin coincidencias.", "Aucun résultat.", "Nessuna corrispondenza.", "لا توجد نتائج.", "ما لقينا والو."],
    ["Category (e.g. direct_debit)", "Categoría (p. ej. direct_debit)", "Catégorie (ex. direct_debit)", "Categoria (es. direct_debit)", "الفئة (مثل direct_debit)", "الفئة (بحال direct_debit)"],
    ["Resolution (what the agent says and does)", "Resolución (lo que el agente dice y hace)", "Résolution (ce que l'agent dit et fait)", "Risoluzione (cosa dice e fa l'operatore)", "الحل (ما يقوله الموظف وما يفعله)", "الحل (شنو كيقول وكيدير الموظف)"],
    ["Describe a customer problem", "Describe un problema de un cliente", "Décrivez un problème client", "Descrivi un problema del cliente", "صف مشكلة عميل", "وصف مشكل ديال كليان"],
    // monitoring, security, patching
    ["Run a sample workload", "Ejecutar una carga de ejemplo", "Lancer une charge d'exemple", "Esegui un carico di esempio", "تشغيل حمل تجريبي", "شعّل حمل تجريبي"],
    ["Reset statistics", "Reiniciar estadísticas", "Réinitialiser les statistiques", "Azzera le statistiche", "إعادة ضبط الإحصائيات", "رجّع الإحصائيات من الأول"],
    ["Refreshes every 3 s.", "Se actualiza cada 3 s.", "Actualisation toutes les 3 s.", "Si aggiorna ogni 3 s.", "يتم التحديث كل 3 ثوانٍ.", "كيتحدث كل 3 ثواني."],
    ["Query", "Consulta", "Requête", "Query", "الاستعلام", "الاستعلام"],
    ["Calls", "Llamadas", "Appels", "Chiamate", "الاستدعاءات", "الاستدعاءات"],
    ["Total ms", "ms totales", "ms totales", "ms totali", "إجمالي ms", "المجموع ms"],
    ["Mean ms", "ms medios", "ms moyennes", "ms medi", "متوسط ms", "المتوسط ms"],
    ["Top 5 by mean time", "Top 5 por tiempo medio", "Top 5 par temps moyen", "Top 5 per tempo medio", "أعلى 5 حسب متوسط الوقت", "أحسن 5 حسب الوقت المتوسط"],
    ["slowest per call", "más lentas por llamada", "les plus lentes par appel", "le più lente per chiamata", "الأبطأ لكل استدعاء", "الأبطأ فكل استدعاء"],
    ["Top 5 by total time", "Top 5 por tiempo total", "Top 5 par temps total", "Top 5 per tempo totale", "أعلى 5 حسب الوقت الإجمالي", "أحسن 5 حسب الوقت الإجمالي"],
    ["most time spent", "más tiempo consumido", "le plus de temps passé", "più tempo impiegato", "الأكثر استهلاكاً للوقت", "لي كتاخد أكثر وقت"],
    ["Top 5 by calls", "Top 5 por llamadas", "Top 5 par appels", "Top 5 per chiamate", "أعلى 5 حسب الاستدعاءات", "أحسن 5 حسب الاستدعاءات"],
    ["most executed", "más ejecutadas", "les plus exécutées", "più eseguite", "الأكثر تنفيذاً", "الأكثر تنفيذا"],
    ["Transparent Data Encryption", "Cifrado transparente de datos", "Chiffrement transparent des données", "Crittografia trasparente dei dati", "التشفير الشفاف للبيانات", "التشفير الشفاف ديال المعطيات"],
    ["Look at the data files", "Mirar los ficheros de datos", "Examiner les fichiers de données", "Guarda i file di dati", "الاطلاع على ملفات البيانات", "شوف ملفات المعطيات"],
    ["Inspect the disk", "Inspeccionar el disco", "Inspecter le disque", "Ispeziona il disco", "فحص القرص", "فحص الديسك"],
    ["Site", "Sede", "Site", "Sede", "الموقع", "الفرع"],
    ["Key length", "Longitud de clave", "Longueur de clé", "Lunghezza chiave", "طول المفتاح", "طول المفتاح"],
    ["Postgres versions", "Versiones de Postgres", "Versions de Postgres", "Versioni di Postgres", "إصدارات Postgres", "نسخ Postgres"],
    ["Available versions", "Versiones disponibles", "Versions disponibles", "Versioni disponibili", "الإصدارات المتاحة", "النسخ لي كاينين"],
    ["Minor patch", "Parche menor", "Correctif mineur", "Patch minore", "تحديث ثانوي", "تحديث صغير"],
    ["Major upgrade", "Actualización mayor", "Mise à niveau majeure", "Aggiornamento maggiore", "ترقية رئيسية", "ترقية كبيرة"],
    ["Apply minor patch", "Aplicar parche menor", "Appliquer le correctif mineur", "Applica patch minore", "تطبيق التحديث الثانوي", "طبق التحديث الصغير"],
    ["Upgrade to Postgres 18", "Actualizar a Postgres 18", "Passer à Postgres 18", "Aggiorna a Postgres 18", "الترقية إلى Postgres 18", "ترقّى لـ Postgres 18"],
    ["Refresh from the EDB repository", "Actualizar desde el repositorio de EDB", "Actualiser depuis le dépôt EDB", "Aggiorna dal repository EDB", "تحديث من مستودع EDB", "حدّث من ريبو EDB"],
    ["Running", "En ejecución", "En cours", "In esecuzione", "قيد التشغيل", "خدام"],
    // SQL, chatbot, dialogs
    ["Run on the cluster", "Ejecutar en el clúster", "Exécuter sur le cluster", "Esegui sul cluster", "التنفيذ على العنقود", "نفذ على الكلستر"],
    ["Run on", "Ejecutar en", "Exécuter sur", "Esegui su", "التنفيذ على", "نفذ على"],
    ["Run", "Ejecutar", "Exécuter", "Esegui", "تنفيذ", "نفذ"],
    ["Clear", "Limpiar", "Effacer", "Cancella", "مسح", "مسح"],
    ["Ask", "Preguntar", "Demander", "Chiedi", "اسأل", "سول"],
    ["⚙ Settings", "⚙ Ajustes", "⚙ Paramètres", "⚙ Impostazioni", "⚙ الإعدادات", "⚙ الإعدادات"],
    ["Hello! Ask me anything about the payments, for example how many were returned, or how many direct debits there are per branch. The agent writes the SQL, runs it read-only on the cluster and explains the result.",
     "¡Hola! Pregúntame lo que quieras sobre los pagos, por ejemplo cuántos fueron devueltos o cuántas domiciliaciones hay por sucursal. El agente escribe el SQL, lo ejecuta en solo lectura en el clúster y explica el resultado.",
     "Bonjour ! Posez-moi n'importe quelle question sur les paiements, par exemple combien ont été retournés ou combien de prélèvements par agence. L'agent écrit le SQL, l'exécute en lecture seule sur le cluster et explique le résultat.",
     "Ciao! Chiedimi qualsiasi cosa sui pagamenti, per esempio quanti sono stati restituiti o quanti addebiti diretti ci sono per filiale. L'agente scrive l'SQL, lo esegue in sola lettura sul cluster e spiega il risultato.",
     "مرحباً! اسألني أي شيء عن المدفوعات، مثلاً كم دفعة أُرجعت أو كم عدد الخصومات المباشرة لكل فرع. يكتب الوكيل استعلام SQL وينفذه للقراءة فقط على العنقود ثم يشرح النتيجة.",
     "سلام! سولني على أي حاجة فالخلاصات، بحال شحال رجع ولا شحال من خصم مباشر فكل فرع. الوكيل كيكتب SQL وكينفذو للقراءة غير على الكلستر وكيشرح ليك النتيجة."],
    ["Start over", "Empezar de nuevo", "Recommencer", "Ricomincia", "البدء من جديد", "بدا من الأول"],
    ["Create cluster", "Crear clúster", "Créer le cluster", "Crea cluster", "إنشاء العنقود", "صاوب الكلستر"],
    ["Copy", "Copiar", "Copier", "Copia", "نسخ", "نسخ"],
    ["Copied", "Copiado", "Copié", "Copiato", "تم النسخ", "تنسخ"],
    ["Collapse ▴", "Contraer ▴", "Réduire ▴", "Comprimi ▴", "طي ▴", "قلّص ▴"],
    ["Expand ▾", "Expandir ▾", "Développer ▾", "Espandi ▾", "توسيع ▾", "وسّع ▾"],
    ["Change the country or the language?", "¿Cambiar el país o el idioma?", "Changer de pays ou de langue ?", "Cambiare paese o lingua?", "تغيير البلد أو اللغة؟", "تبدل البلاد ولا اللغة؟"],
    ["Remove and choose again", "Eliminar y elegir de nuevo", "Supprimer et choisir à nouveau", "Rimuovi e scegli di nuovo", "إزالة والاختيار من جديد", "حيّد وختار من جديد"],
    ["Something went wrong", "Algo salió mal", "Une erreur est survenue", "Qualcosa è andato storto", "حدث خطأ ما", "وقع شي مشكل"],
  ];
  const DICT = {};
  LANGS.forEach(l => { DICT[l] = {}; });
  ROWS.forEach(r => LANGS.forEach((l, i) => { DICT[l][r[0]] = r[i + 1]; }));

  let lang = "en";
  const tr = s => {
    if (lang === "en") return s;
    const t = s.trim(), v = DICT[lang][t];
    return v ? s.replace(t, () => v) : s;
  };
  // What each node held in English and what we put there, so a language change (or the app writing new English) is handled.
  const texts = new WeakMap(), attrs = new WeakMap();

  function fixText(n) {
    const cur = n.nodeValue, st = texts.get(n), en = st && cur === st.tr ? st.en : cur, out = tr(en);
    if (out !== cur) { texts.set(n, { en, tr: out }); n.nodeValue = out; }
  }
  function fixAttr(el, a) {
    const cur = el.getAttribute(a);
    if (cur == null) return;
    const m = attrs.get(el) || {}, st = m[a], en = st && cur === st.tr ? st.en : cur, out = tr(en);
    if (out !== cur) { m[a] = { en, tr: out }; attrs.set(el, m); el.setAttribute(a, out); }
  }
  const SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, PRE: 1, CODE: 1 };
  function walk(root) {
    if (root.nodeType === 3) { if (!SKIP[root.parentNode && root.parentNode.nodeName]) fixText(root); return; }
    if (root.nodeType !== 1 || SKIP[root.nodeName]) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: n => SKIP[n.parentNode.nodeName] ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
    for (let n = w.nextNode(); n; n = w.nextNode()) fixText(n);
    [root, ...root.querySelectorAll("[placeholder],[title],[aria-label]")].forEach(e => ["placeholder", "title", "aria-label"].forEach(a => fixAttr(e, a)));
  }
  new MutationObserver(ms => {
    for (const m of ms) {
      if (m.type === "characterData") { if (!SKIP[m.target.parentNode && m.target.parentNode.nodeName]) fixText(m.target); }
      else if (m.type === "attributes") fixAttr(m.target, m.attributeName);
      else m.addedNodes.forEach(walk);
    }
  }).observe(document.documentElement, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ["placeholder", "title", "aria-label"] });

  window.UI = {
    t: s => tr(s),
    // the interface follows the data language of the cluster; Arabic and Darija also mirror the layout
    setLang(l) {
      l = DICT[l] ? l : "en";
      if (l === lang) return;
      lang = l;
      document.documentElement.dir = l === "ar" || l === "dr" ? "rtl" : "ltr";
      walk(document.body);
    },
  };
})();
