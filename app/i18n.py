"""Languages of the demo data.

The language chosen with the country decides what is *inserted*: the resolution table and its knowledge-base texts, the
sample issues, counterparties, system messages and the language the AI is asked to write in. Codes, statuses and table
names stay in English. Morocco also supports Darija (Moroccan Arabic, Arabic script) next to Modern Standard Arabic and
French. server.py keeps the English resolution rows (category, action); a pack only translates symptom and resolution,
in the same order.
"""

LANG_NAMES = {"en": "English", "es": "Español", "fr": "Français", "it": "Italiano",
              "ar": "العربية الفصحى (Arabic)", "dr": "الدارجة المغربية (Darija)"}
# The first language of a country is its default. Every other country, and a multi-country network, uses English.
COUNTRY_LANGS = {"ma": ["dr", "ar", "fr", "en"], "es": ["es", "en"], "fr": ["fr", "en"], "it": ["it", "en"]}
MULTILINGUAL_COUNTRIES = {"ma"}  # their customers mix Darija, Arabic and French: always a multilingual embedding model


def countries_of(code):
    return code[len("multi:"):].split(",") if isinstance(code, str) and code.startswith("multi:") else [code]


def langs_for(code):
    return COUNTRY_LANGS.get(code, ["en"])


def default_lang(code):
    return langs_for(code)[0]


def valid_lang(code, lang):
    return lang in langs_for(code)


def multilingual_embeddings(code, lang):
    return lang != "en" or bool(MULTILINGUAL_COUNTRIES & set(countries_of(code)))


def pack(lang):
    return {**PACKS["en"], **PACKS.get(lang, {})}


# (symptom, resolution) in the order of server.RESOLUTIONS
ES_RES = [
    ("Transferencia rechazada por saldo insuficiente en la cuenta (motivo AM04)",
     "Explica al cliente que la transferencia se rechazó por falta de fondos y que no se ha cargado nada. Cuando la cuenta tenga saldo se puede enviar de nuevo; podemos reenviarla por el cliente."),
    ("Transferencia devuelta porque el IBAN del beneficiario no es válido o está cerrado (motivo AC01/AC04)",
     "Pide al cliente que confirme el IBAN con el beneficiario y que cree una nueva transferencia. El importe devuelto ya está de nuevo en la cuenta."),
    ("El beneficiario dice que la transferencia no ha llegado, transferencia aún pendiente",
     "Las transferencias nacionales se liquidan en un día hábil. Facilita la referencia del pago, comprueba la fecha valor y pide al cliente que espere hasta el final del siguiente día hábil antes de abrir una investigación."),
    ("Se cobró al cliente una comisión en una transferencia que debería ser gratuita",
     "Pide disculpas, confirma que la comisión no se aplica a este producto y reembolsa la comisión en la cuenta."),
    ("Se pagó dos veces al proveedor la misma factura",
     "Confirma el pago duplicado e inicia una solicitud de devolución al banco del proveedor. La devolución tarda hasta diez días hábiles; se avisará al cliente en cuanto vuelvan los fondos."),
    ("Pago a proveedor bloqueado por el límite diario de pagos",
     "Explica el límite diario de la cuenta. Cuando se amplíe el límite o empiece el día siguiente, el pago se puede liberar de nuevo; lo reenviamos."),
    ("Fichero de nóminas rechazado parcialmente, algunos empleados no cobraron",
     "Identifica las líneas rechazadas (normalmente IBAN no válidos o fondos insuficientes en el lote). Corrige los datos y reenvía solo los pagos rechazados para que nadie cobre dos veces."),
    ("Nóminas ejecutadas tarde por superar la hora de corte",
     "Los ficheros de nóminas recibidos después del corte de las 14:00 se ejecutan el siguiente día hábil. Explica la hora de corte y recomienda enviar los ficheros antes en días de cobro."),
    ("Adeudo devuelto por el banco del deudor por fondos insuficientes",
     "La cuenta del deudor no tenía fondos en la fecha de vencimiento. El adeudo puede presentarse de nuevo pasados cinco días hábiles; lo volvemos a presentar."),
    ("El deudor discute el adeudo y el banco lo devolvió",
     "Explica que el deudor tiene derecho a devolver un adeudo y que el acreedor debe resolver el asunto directamente con el deudor. Sin acción sobre el pago; ofrece una copia del mandato."),
    ("El cliente no reconoce un cargo de domiciliación (no autorizado)",
     "Un cliente puede pedir el reembolso de una domiciliación no autorizada en un plazo de 13 meses. Reembolsa el cargo, revoca el mandato para que no se vuelva a cobrar e informa al cliente."),
    ("Cobro duplicado del mismo acreedor (domiciliación duplicada)",
     "Confirma el duplicado y reembolsa el cargo duplicado; el mandato autorizado sigue activo."),
    ("El cliente quiere cancelar un mandato de domiciliación",
     "Revoca el mandato. Recuerda al cliente que también avise al acreedor y que los cargos ya en curso aún pueden adeudarse."),
    ("El cliente sospecha de fraude o de un pago que no hizo",
     "No prometas un reembolso. Bloquea la actividad, toma los datos y escala al equipo de fraude, que contactará con el cliente en un día hábil."),
]

FR_RES = [
    ("Virement rejeté pour provision insuffisante sur le compte (motif AM04)",
     "Expliquez au client que le virement a été rejeté faute de fonds et que rien n'a été débité. Une fois le compte approvisionné, le virement peut être renvoyé ; nous pouvons le soumettre à nouveau pour le client."),
    ("Virement retourné car l'IBAN du bénéficiaire est invalide ou clos (motif AC01/AC04)",
     "Demandez au client de confirmer l'IBAN auprès du bénéficiaire, puis de créer un nouveau virement. Le montant retourné est déjà revenu sur le compte."),
    ("Le bénéficiaire dit ne pas avoir reçu le virement, virement toujours en attente",
     "Les virements nationaux sont réglés en un jour ouvré. Communiquez la référence du paiement, vérifiez la date de valeur et demandez au client d'attendre la fin du jour ouvré suivant avant d'ouvrir une recherche."),
    ("Le client a payé des frais sur un virement qui devrait être gratuit",
     "Excusez-vous, confirmez que ces frais ne s'appliquent pas à ce produit et remboursez les frais sur le compte."),
    ("Le fournisseur a été payé deux fois pour la même facture",
     "Confirmez le doublon et lancez une demande de retour de fonds auprès de la banque du fournisseur. Le retour prend jusqu'à dix jours ouvrés ; le client sera prévenu dès que les fonds reviennent."),
    ("Paiement fournisseur bloqué par le plafond de paiement quotidien",
     "Expliquez le plafond quotidien du compte. Une fois le plafond relevé ou le jour suivant commencé, le paiement peut être libéré ; nous le soumettons à nouveau."),
    ("Fichier de paie partiellement rejeté, des salariés n'ont pas été payés",
     "Identifiez les lignes rejetées (en général IBAN invalides ou fonds insuffisants sur le lot). Corrigez les données et ne soumettez à nouveau que les paiements rejetés pour que personne ne soit payé deux fois."),
    ("Paie exécutée en retard après l'heure limite",
     "Les fichiers de paie reçus après l'heure limite de 14h00 sont exécutés le jour ouvré suivant. Expliquez l'heure limite et recommandez d'envoyer les fichiers plus tôt les jours de paie."),
    ("Encaissement retourné par la banque du débiteur pour provision insuffisante",
     "Le compte du débiteur n'avait pas de fonds à l'échéance. L'encaissement peut être représenté après cinq jours ouvrés ; nous le représentons."),
    ("Le débiteur conteste l'encaissement et la banque l'a retourné",
     "Expliquez que le débiteur a le droit de retourner un encaissement et que le créancier doit régler l'affaire directement avec lui. Aucune action sur le paiement ; proposez une copie du mandat."),
    ("Le client ne reconnaît pas un prélèvement (non autorisé)",
     "Un client peut demander le remboursement d'un prélèvement non autorisé dans un délai de 13 mois. Remboursez le prélèvement, révoquez le mandat pour qu'il ne puisse plus être prélevé et informez le client."),
    ("Le client a été prélevé deux fois par le même créancier (prélèvement en double)",
     "Confirmez le doublon et remboursez le prélèvement en double ; le mandat autorisé reste actif."),
    ("Le client veut résilier un mandat de prélèvement",
     "Révoquez le mandat. Rappelez au client de prévenir aussi le créancier et que les prélèvements déjà en cours peuvent encore être débités."),
    ("Le client soupçonne une fraude ou un paiement qu'il n'a pas effectué",
     "Ne promettez aucun remboursement. Bloquez l'activité, relevez les détails et escaladez à l'équipe fraude, qui contactera le client sous un jour ouvré."),
]

IT_RES = [
    ("Bonifico respinto per fondi insufficienti sul conto (causale AM04)",
     "Spiega al cliente che il bonifico è stato respinto per mancanza di fondi e che non è stato addebitato nulla. Dopo aver ricaricato il conto il bonifico può essere inviato di nuovo; possiamo reinviarlo noi per il cliente."),
    ("Bonifico restituito perché l'IBAN del beneficiario non è valido o è chiuso (causale AC01/AC04)",
     "Chiedi al cliente di confermare l'IBAN con il beneficiario e di creare un nuovo bonifico. L'importo restituito è già tornato sul conto."),
    ("Il beneficiario dice che il bonifico non è arrivato, bonifico ancora in sospeso",
     "I bonifici nazionali vengono regolati entro un giorno lavorativo. Comunica il riferimento del pagamento, controlla la data valuta e chiedi al cliente di attendere la fine del giorno lavorativo successivo prima di aprire una ricerca."),
    ("Al cliente è stata addebitata una commissione su un bonifico che dovrebbe essere gratuito",
     "Scusati, conferma che la commissione non si applica a questo prodotto e rimborsala sul conto."),
    ("Il fornitore è stato pagato due volte per la stessa fattura",
     "Conferma il pagamento doppio e avvia una richiesta di richiamo alla banca del fornitore. Il richiamo richiede fino a dieci giorni lavorativi; il cliente sarà avvisato appena i fondi rientrano."),
    ("Pagamento al fornitore bloccato dal limite giornaliero di pagamento",
     "Spiega il limite giornaliero del conto. Dopo l'aumento del limite o all'inizio del giorno successivo il pagamento può essere sbloccato; lo reinviamo."),
    ("File stipendi respinto in parte, alcuni dipendenti non sono stati pagati",
     "Individua le righe respinte (di solito IBAN non validi o fondi insufficienti sul lotto). Correggi i dati e reinvia solo i pagamenti respinti in modo che nessuno sia pagato due volte."),
    ("Stipendi eseguiti in ritardo dopo l'orario limite",
     "I file stipendi ricevuti dopo l'orario limite delle 14:00 vengono eseguiti il giorno lavorativo successivo. Spiega l'orario limite e raccomanda di inviare i file prima nei giorni di paga."),
    ("Incasso restituito dalla banca del debitore per fondi insufficienti",
     "Il conto del debitore non aveva fondi alla scadenza. L'incasso può essere ripresentato dopo cinque giorni lavorativi; lo ripresentiamo noi."),
    ("Il debitore contesta l'incasso e la banca lo ha restituito",
     "Spiega che il debitore ha il diritto di restituire un incasso e che il creditore deve risolvere la questione direttamente con il debitore. Nessuna azione sul pagamento; offri una copia del mandato."),
    ("Il cliente non riconosce un addebito diretto (non autorizzato)",
     "Un cliente può chiedere il rimborso di un addebito diretto non autorizzato entro 13 mesi. Rimborsa l'addebito, revoca il mandato affinché non possa essere addebitato di nuovo e informa il cliente."),
    ("Al cliente è stato addebitato due volte lo stesso importo dallo stesso creditore (addebito diretto duplicato)",
     "Conferma il duplicato e rimborsa l'addebito duplicato; il mandato autorizzato resta attivo."),
    ("Il cliente vuole annullare un mandato di addebito diretto",
     "Revoca il mandato. Ricorda al cliente di avvisare anche il creditore e che gli addebiti già in corso potrebbero essere ancora addebitati."),
    ("Il cliente sospetta una frode o un pagamento che non ha effettuato",
     "Non promettere un rimborso. Blocca l'operatività, raccogli i dettagli e inoltra al team antifrode, che contatterà il cliente entro un giorno lavorativo."),
]

AR_RES = [
    ("تحويل مرفوض بسبب عدم كفاية الرصيد في الحساب (السبب AM04)",
     "اشرح للعميل أن التحويل رُفض لعدم وجود رصيد كاف وأنه لم يتم خصم أي مبلغ. بعد تغذية الحساب يمكن إرسال التحويل من جديد، ويمكننا إعادة إرساله نيابة عن العميل."),
    ("تحويل مُرجَع لأن رقم IBAN الخاص بالمستفيد غير صالح أو مغلق (السبب AC01/AC04)",
     "اطلب من العميل التأكد من رقم IBAN مع المستفيد ثم إنشاء تحويل جديد. المبلغ المُرجَع عاد بالفعل إلى الحساب."),
    ("المستفيد يقول إن التحويل لم يصل، والتحويل ما زال قيد المعالجة",
     "التحويلات المحلية تتم تسويتها خلال يوم عمل واحد. زوّد العميل بمرجع العملية وتحقق من تاريخ القيمة، واطلب منه الانتظار حتى نهاية يوم العمل التالي قبل فتح طلب تتبع."),
    ("تم احتساب عمولة على تحويل يفترض أن يكون مجانياً",
     "اعتذر وأكد أن العمولة لا تنطبق على هذا المنتج ثم أعد مبلغ العمولة إلى الحساب."),
    ("تم الدفع للمورّد مرتين عن نفس الفاتورة",
     "أكد وجود الدفع المكرر وابدأ طلب استرجاع لدى بنك المورّد. يستغرق الاسترجاع حتى عشرة أيام عمل، وسيتم إخبار العميل بمجرد عودة الأموال."),
    ("دفعة المورّد محجوبة بسبب الحد اليومي للمدفوعات",
     "اشرح الحد اليومي للحساب. بعد رفع الحد أو بداية اليوم التالي يمكن تحرير الدفعة من جديد، ونقوم بإعادة إرسالها."),
    ("ملف الرواتب مرفوض جزئياً ولم يتقاض بعض الموظفين أجورهم",
     "حدد الأسطر المرفوضة (غالباً بسبب أرقام IBAN غير صالحة أو عدم كفاية الرصيد للدفعة). صحح البيانات وأعد إرسال الدفعات المرفوضة فقط حتى لا يُدفع لأحد مرتين."),
    ("تنفيذ الرواتب متأخراً بعد انتهاء وقت الإغلاق",
     "ملفات الرواتب المستلمة بعد وقت الإغلاق (14:00) تُنفذ في يوم العمل التالي. اشرح وقت الإغلاق وانصح بإرسال الملفات مبكراً في أيام صرف الأجور."),
    ("تحصيل مُرجَع من بنك المدين لعدم كفاية الرصيد",
     "لم يكن في حساب المدين رصيد في تاريخ الاستحقاق. يمكن تقديم التحصيل من جديد بعد خمسة أيام عمل، ونقوم بإعادة تقديمه."),
    ("المدين يعترض على التحصيل وقد أرجعه البنك",
     "اشرح أن للمدين الحق في إرجاع التحصيل وأن على الدائن تسوية الأمر مع المدين مباشرة. لا إجراء على الدفعة؛ اعرض نسخة من التفويض."),
    ("العميل لا يتعرف على خصم مباشر (غير مصرح به)",
     "يحق للعميل طلب استرداد الخصم المباشر غير المصرح به خلال 13 شهراً. أعد مبلغ الخصم وألغِ التفويض حتى لا يُخصم مجدداً وأخبر العميل."),
    ("تم خصم المبلغ من العميل مرتين من نفس الدائن (خصم مباشر مكرر)",
     "أكد التكرار وأعد المبلغ المكرر؛ يبقى التفويض المصرح به ساري المفعول."),
    ("العميل يريد إلغاء تفويض خصم مباشر",
     "ألغِ التفويض. ذكّر العميل بإبلاغ الدائن أيضاً وبأن الخصومات الجارية قد تُخصم مع ذلك."),
    ("العميل يشتبه في احتيال أو في عملية لم يقم بها",
     "لا تعد باسترداد المبلغ. أوقف النشاط على الحساب، دوّن التفاصيل وحوّل الملف إلى فريق مكافحة الاحتيال الذي سيتصل بالعميل خلال يوم عمل واحد."),
]

DR_RES = [
    ("التحويل تّرفض حيت ماكاينش الرصيد الكافي فالحساب (السبب AM04)",
     "شرح للكليان بلي التحويل تّرفض حيت ماكاينش الفلوس الكافية وبلي ما تخصم والو. من بعد ما يعمر الحساب، نقدرو نعاودو نصيفطو التحويل، ونقدرو نعاودو نصيفطوه بلاصتو."),
    ("التحويل رجع حيت IBAN ديال المستفيد ماشي صحيح ولا مسدود (السبب AC01/AC04)",
     "سول الكليان يتأكد من IBAN مع المستفيد من بعد يدير تحويل جديد. الفلوس لي رجعات رجعو ديجا للحساب."),
    ("المستفيد كيقول التحويل مازال ماوصلش، والتحويل مازال فالانتظار",
     "التحويلات الداخلية كيتسوّاو فنهار خدمة واحد. عطي الكليان المرجع ديال العملية، شوف تاريخ القيمة، وقول ليه يتسنى حتى لآخر نهار الخدمة الجاي قبل ما نفتحو طلب تتبع."),
    ("تخصمات على الكليان عمولة على تحويل خاصو يكون بلا فلوس",
     "اعتذر، أكد بلي هاد العمولة ما كاتطبقش على هاد المنتوج ورجع العمولة للحساب."),
    ("تخلص المورد جوج مرات على نفس الفاتورة",
     "أكد بلي الخلاص تعاود وبدا طلب استرجاع عند بنك المورد. الاسترجاع كياخد حتى عشرة أيام ديال الخدمة، وغادي نعلمو الكليان من ما ترجع الفلوس."),
    ("خلاص المورد تحبس بسبب الحد اليومي ديال الخلاص",
     "شرح الحد اليومي ديال الحساب. من بعد ما يتزاد الحد ولا يبدا نهار جديد، نقدرو نحرّرو الخلاص، وغادي نعاودو نصيفطوه."),
    ("ملف الأجور تّرفض جزئيا وشي موظفين ما خدماوش الأجرة",
     "حدد السطور لي تّرفضات (غالبا IBAN ماشي صحيح ولا الرصيد ما كافيش). صلح المعطيات وعاود صيفط غير الخلاصات لي تّرفضو باش حتى واحد ما يتخلص جوج مرات."),
    ("الأجور تنفذات متأخرة من بعد وقت الإغلاق",
     "ملفات الأجور لي كيوصلو من بعد 14:00 كيتنفذو نهار الخدمة الجاي. شرح وقت الإغلاق ونصح الكليان يصيفط الملفات بكري فأيام الأجرة."),
    ("التحصيل رجع من بنك المدين حيت ماكاينش الرصيد",
     "حساب المدين ماكانش فيه الفلوس نهار الاستحقاق. نقدرو نقدمو التحصيل من جديد من بعد خمسة أيام ديال الخدمة، وغادي نعاودو نقدمو."),
    ("المدين معترض على التحصيل والبنك رجّعو",
     "شرح بلي المدين عندو الحق يرجّع التحصيل وبلي الدائن خاصو يسوي الموضوع مع المدين بوحدو. ما كاين حتى إجراء على الخلاص؛ عرض على الكليان نسخة من التفويض."),
    ("الكليان ما كيعرفش خصم مباشر (ما عطاش الإذن)",
     "الكليان عندو الحق يطلب استرجاع الخصم المباشر لي ما عطاش الإذن فيه فـ 13 شهر. رجع الفلوس، ألغي التفويض باش ما يتخصمش مرة أخرى، وعلم الكليان."),
    ("تخصم للكليان جوج مرات من نفس الدائن (خصم مباشر مكرر)",
     "أكد التكرار ورجع الخصم المكرر؛ التفويض الصحيح كيبقى خدام."),
    ("الكليان بغا يلغي تفويض الخصم المباشر",
     "ألغي التفويض. ذكّر الكليان يعلم حتى الدائن، وبلي الخصومات لي ديجا بدات يقدرو يتخصمو."),
    ("الكليان كيشك فشي احتيال ولا عملية ما درهاش",
     "ما توعدش بالاسترجاع. حبس الحركة، خود المعطيات وصيفط الملف لفريق الاحتيال لي غادي يتصل بالكليان فنهار خدمة واحد."),
]

# The eight sample issues (subject, what the customer says), in the order of server.SCENARIOS.
EN_SCENARIOS = [
    ("Transfer to my landlord was rejected", "Hi, my transfer to the landlord came back as rejected for insufficient funds but I did have the money this morning. Can you send it again?"),
    ("I do not recognise this direct debit", "Call notes: customer sees a direct debit charge they never authorised and wants the money back and no more charges from this company."),
    ("Some employees were not paid", "Call notes: payroll file for this month was partially rejected, three employees did not get their salary today."),
    ("Collection from my customer came back", "One of the collections we presented was returned. The debtor says they had no funds on the due date. What can we do?"),
    ("Supplier invoice paid twice", "We paid the same supplier invoice two times by mistake, please help us get one of the payments back."),
    ("Transfer has not reached the beneficiary", "Call notes: customer sent a transfer yesterday and the beneficiary says nothing has arrived yet."),
    ("Cancel my Fitness Club direct debit", "Hello, I want to cancel the direct debit for the fitness club, I am not going to use it any more."),
    ("I was charged a fee on a transfer", "I was charged a commission on a transfer, my contract says domestic transfers are free."),
]
ES_SCENARIOS = [
    ("Mi transferencia al casero fue rechazada", "Hola, mi transferencia al casero ha vuelto rechazada por fondos insuficientes pero esta mañana sí tenía el dinero. ¿Pueden enviarla otra vez?"),
    ("No reconozco este recibo domiciliado", "Notas de la llamada: el cliente ve un cargo domiciliado que nunca autorizó y quiere que le devuelvan el dinero y que esa empresa no vuelva a cobrarle."),
    ("A algunos empleados no se les pagó", "Notas de la llamada: el fichero de nóminas de este mes se rechazó parcialmente, tres empleados no han cobrado su salario hoy."),
    ("Un adeudo a mi cliente ha sido devuelto", "Uno de los adeudos que presentamos ha sido devuelto. El deudor dice que no tenía fondos en la fecha de vencimiento. ¿Qué podemos hacer?"),
    ("Factura de proveedor pagada dos veces", "Hemos pagado dos veces la misma factura de un proveedor por error, por favor ayúdenos a recuperar uno de los pagos."),
    ("La transferencia no ha llegado al beneficiario", "Notas de la llamada: el cliente envió una transferencia ayer y el beneficiario dice que todavía no ha llegado nada."),
    ("Cancelar mi domiciliación del gimnasio", "Hola, quiero cancelar la domiciliación del gimnasio, ya no lo voy a usar más."),
    ("Me cobraron una comisión en una transferencia", "Me han cobrado una comisión en una transferencia, mi contrato dice que las transferencias nacionales son gratuitas."),
]
FR_SCENARIOS = [
    ("Mon virement au propriétaire a été rejeté", "Bonjour, mon virement au propriétaire est revenu rejeté pour provision insuffisante alors que j'avais l'argent ce matin. Pouvez-vous le renvoyer ?"),
    ("Je ne reconnais pas ce prélèvement", "Notes d'appel : le client voit un prélèvement qu'il n'a jamais autorisé et veut être remboursé, sans nouveaux prélèvements de cette société."),
    ("Des salariés n'ont pas été payés", "Notes d'appel : le fichier de paie de ce mois a été partiellement rejeté, trois salariés n'ont pas reçu leur salaire aujourd'hui."),
    ("L'encaissement de mon client est revenu", "Un des encaissements que nous avons présentés a été rejeté. Le débiteur dit qu'il n'avait pas de fonds à l'échéance. Que pouvons-nous faire ?"),
    ("Facture fournisseur payée deux fois", "Nous avons payé deux fois la même facture fournisseur par erreur, aidez-nous à récupérer l'un des paiements, s'il vous plaît."),
    ("Le virement n'est pas arrivé chez le bénéficiaire", "Notes d'appel : le client a envoyé un virement hier et le bénéficiaire dit n'avoir encore rien reçu."),
    ("Résilier mon prélèvement de la salle de sport", "Bonjour, je veux résilier le prélèvement de la salle de sport, je ne vais plus l'utiliser."),
    ("On m'a facturé des frais sur un virement", "On m'a prélevé une commission sur un virement, mon contrat indique que les virements nationaux sont gratuits."),
]
IT_SCENARIOS = [
    ("Il mio bonifico al padrone di casa è stato rifiutato", "Buongiorno, il mio bonifico al padrone di casa è tornato indietro per fondi insufficienti, ma stamattina il denaro c'era. Potete inviarlo di nuovo?"),
    ("Non riconosco questo addebito diretto", "Note della chiamata: il cliente vede un addebito diretto che non ha mai autorizzato e vuole il rimborso e nessun altro addebito da questa società."),
    ("Alcuni dipendenti non sono stati pagati", "Note della chiamata: il file degli stipendi di questo mese è stato respinto in parte, tre dipendenti oggi non hanno ricevuto lo stipendio."),
    ("L'incasso dal mio cliente è tornato indietro", "Uno degli incassi che abbiamo presentato è stato restituito. Il debitore dice di non avere avuto fondi alla scadenza. Cosa possiamo fare?"),
    ("Fattura del fornitore pagata due volte", "Abbiamo pagato per errore due volte la stessa fattura di un fornitore, aiutateci a recuperare uno dei pagamenti."),
    ("Il bonifico non è arrivato al beneficiario", "Note della chiamata: il cliente ha inviato un bonifico ieri e il beneficiario dice che non è ancora arrivato nulla."),
    ("Annullare l'addebito diretto della palestra", "Salve, vorrei annullare l'addebito diretto della palestra, non la frequenterò più."),
    ("Mi è stata addebitata una commissione su un bonifico", "Mi hanno addebitato una commissione su un bonifico, il mio contratto dice che i bonifici nazionali sono gratuiti."),
]
AR_SCENARIOS = [
    ("تم رفض تحويلي إلى مالك الشقة", "مرحباً، تم رفض تحويلي إلى مالك الشقة بسبب عدم كفاية الرصيد، لكنني كنت أملك المبلغ هذا الصباح. هل يمكنكم إعادة إرساله؟"),
    ("لا أعرف هذا الخصم المباشر", "ملاحظات المكالمة: العميل يرى خصماً مباشراً لم يأذن به ويريد استرجاع أمواله وعدم الخصم منه مجدداً من طرف هذه الشركة."),
    ("بعض الموظفين لم يتقاضوا أجورهم", "ملاحظات المكالمة: تم رفض ملف رواتب هذا الشهر جزئياً، وثلاثة موظفين لم يتسلموا رواتبهم اليوم."),
    ("تم إرجاع التحصيل من عميلي", "تم إرجاع أحد التحصيلات التي قدمناها. يقول المدين إنه لم يكن لديه رصيد في تاريخ الاستحقاق. ماذا يمكننا أن نفعل؟"),
    ("تم دفع فاتورة المورّد مرتين", "دفعنا فاتورة المورّد نفسها مرتين عن طريق الخطأ، نرجو مساعدتنا على استرجاع إحدى الدفعتين."),
    ("التحويل لم يصل إلى المستفيد", "ملاحظات المكالمة: أرسل العميل تحويلاً أمس ويقول المستفيد إن شيئاً لم يصله بعد."),
    ("أريد إلغاء الخصم المباشر الخاص بالنادي الرياضي", "مرحباً، أريد إلغاء الخصم المباشر الخاص بالنادي الرياضي، لن أستعمله بعد الآن."),
    ("تم احتساب عمولة على تحويل", "تم احتساب عمولة على تحويل، وعقدي ينص على أن التحويلات المحلية مجانية."),
]
DR_SCENARIOS = [
    ("التحويل ديالي لصاحب الكرا تّرفض", "سلام، التحويل ديالي لصاحب الكرا رجع مرفوض حيت ماكاينش الرصيد، ولكن كانت عندي الفلوس هاد الصباح. واش تقدرو تعاودو تصيفطوه؟"),
    ("ما عرفتش هاد الخصم المباشر", "ملاحظات المكالمة: الكليان شاف خصم مباشر ما عطاش الإذن فيه وكيبغي الفلوس ترجع ليه وهاد الشركة ما تخصمش منو مرة أخرى."),
    ("شي موظفين ما خدماوش الأجرة", "ملاحظات المكالمة: ملف الأجور ديال هاد الشهر تّرفض جزئيا، تلاتة ديال الموظفين ما توصلوش بالأجرة ديالهم اليوم."),
    ("التحصيل ديال الكليان ديالي رجع", "واحد من التحصيلات لي قدمنا تّرجع. المدين كيقول ماكانتش عندو الفلوس نهار الاستحقاق. أشنو نقدرو نديرو؟"),
    ("فاتورة المورد تخلصات جوج مرات", "خلصنا نفس الفاتورة ديال المورد جوج مرات بالغلط، عافاكم عاونونا نرجعو وحدة من الخلاصات."),
    ("التحويل ما وصلش للمستفيد", "ملاحظات المكالمة: الكليان صيفط تحويل البارح والمستفيد كيقول مازال ماوصل والو."),
    ("بغيت نلغي الخصم المباشر ديال النادي", "سلام، بغيت نلغي الخصم المباشر ديال نادي الرياضة، ما بقيتش غادي نستعملو."),
    ("تخصمات ليا عمولة على تحويل", "تخصمات ليا عمولة على تحويل، والعقد ديالي كيقول التحويلات الداخلية بلا فلوس."),
]

# Moroccan month names (the Gregorian calendar as used in Morocco), shared by Arabic and Darija.
MA_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "ماي", "يونيو", "يوليوز", "غشت", "شتنبر", "أكتوبر", "نونبر", "دجنبر"]
# Company names of Moroccan customers are written in Latin letters, as on their bank cards and contracts.
MA_BUSINESS = ["Atlas Logistique", "Maghreb Alimentation", "Solaris Énergie", "Textiles du Nord", "Orbite Software", "Hôtels de la Côte",
               "Sommet Motors", "Aurore Pharma", "Domaine des Vignes", "Tecnova", "Brise Distribution", "Clé Construction"]

PACKS = {
    "en": {
        "business": ["Atlas Logistics", "Meridian Foods", "Solaris Energy", "Northwind Textiles", "Orbit Software", "Coastline Hotels",
                     "Summit Motors", "Aurora Pharma", "Harvest Wines", "Tecnova", "Breeze Retail", "Keystone Construction"],
        "suppliers": ["Paper Supplies Co", "Office Depot", "Cloudhost", "CleanPro Services", "Rapid Transport", "Accounting Partners"],
        "creditors": ["Energy Utility", "Mobile Telecom", "Insurance Group", "Water Services", "Fitness Club", "Streaming Service",
                      "Broadband Provider", "Gas Network"],
        "debtors": ["Sunrise Dental Clinic", "Hardware Moya", "Plaza Cafe", "Route Driving School", "Saint Joseph School", "Golden Wheat Bakery"],
        "months": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
        "scenarios": EN_SCENARIOS,
        "res": None,
        "payroll": "Payroll {month} · {name}",
        "reply": 'Dear {name}, thank you for contacting us about "{subject}". {resolution}',
        "fee_label": "Bank fee refund", "refund_label": "Refund · {cp}",
        "note_retry": "Payment re-submitted (pending).",
        "note_recall": "Recall requested; payment marked as returned (DUPL).",
        "note_refund": "Refunded {amount} {currency}.", "note_mandate": "Mandate revoked.",
        "sys_action": "Action {action} approved by {agent}. {note}", "sys_closed": "Closed manually by {agent}.",
        "lang_name": "English", "hint": "", "ts": "english",
        "questions": ["How many payments are there?", "How many payments failed or were returned?", "How many direct debits per branch?"],
    },
    "es": {
        "business": ["Atlas Logística", "Meridiano Alimentación", "Solaris Energía", "Textiles del Norte", "Órbita Software", "Hoteles de la Costa",
                     "Motor Cumbre", "Aurora Farma", "Bodegas Cosecha", "Tecnova", "Comercio Brisa", "Construcciones Clave"],
        "suppliers": ["Suministros de Papel SL", "Material de Oficina", "Alojamiento Cloud", "Servicios de Limpieza Pro", "Transporte Rápido", "Asesoría Contable"],
        "creditors": ["Compañía Eléctrica", "Telefonía Móvil", "Grupo Asegurador", "Aguas Municipales", "Gimnasio Fitness Club", "Plataforma de Streaming",
                      "Proveedor de Banda Ancha", "Red de Gas"],
        "debtors": ["Clínica Dental Amanecer", "Ferretería Moya", "Cafetería La Plaza", "Autoescuela Ruta", "Colegio San José", "Panadería Trigo Dorado"],
        "months": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "scenarios": ES_SCENARIOS, "res": ES_RES,
        "payroll": "Nómina {month} · {name}",
        "reply": 'Estimado/a {name}, gracias por contactar con nosotros sobre "{subject}". {resolution}',
        "fee_label": "Reembolso de comisión bancaria", "refund_label": "Reembolso · {cp}",
        "note_retry": "Pago reenviado (pendiente).",
        "note_recall": "Devolución solicitada; pago marcado como devuelto (DUPL).",
        "note_refund": "Reembolsados {amount} {currency}.", "note_mandate": "Mandato revocado.",
        "sys_action": "Acción {action} aprobada por {agent}. {note}", "sys_closed": "Cerrado manualmente por {agent}.",
        "lang_name": "Spanish", "hint": "", "ts": "spanish",
        "questions": ["¿Cuántos pagos hay?", "¿Cuántos pagos fallaron o fueron devueltos?", "¿Cuántas domiciliaciones hay por sucursal?"],
    },
    "fr": {
        "business": ["Atlas Logistique", "Méridien Alimentation", "Solaris Énergie", "Textiles du Nord", "Orbite Logiciels", "Hôtels de la Côte",
                     "Sommet Automobiles", "Aurore Pharma", "Vins de Récolte", "Tecnova", "Brise Distribution", "Clé de Voûte Construction"],
        "suppliers": ["Papeterie Fournitures", "Bureau Express", "Hébergement Cloud", "Nettoyage Pro Services", "Transport Rapide", "Cabinet Comptable Associés"],
        "creditors": ["Fournisseur d'énergie", "Opérateur mobile", "Groupe d'assurance", "Services des eaux", "Salle de sport Fitness Club", "Service de streaming",
                      "Fournisseur d'accès internet", "Réseau de gaz"],
        "debtors": ["Cabinet Dentaire Soleil Levant", "Quincaillerie Moreau", "Café de la Place", "Auto-école de la Route", "École Saint-Joseph", "Boulangerie Blé d'Or"],
        "months": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
        "scenarios": FR_SCENARIOS, "res": FR_RES,
        "payroll": "Paie {month} · {name}",
        "reply": 'Bonjour {name}, merci de nous avoir contactés au sujet de « {subject} ». {resolution}',
        "fee_label": "Remboursement de frais bancaires", "refund_label": "Remboursement · {cp}",
        "note_retry": "Paiement soumis à nouveau (en attente).",
        "note_recall": "Retour de fonds demandé ; paiement marqué comme retourné (DUPL).",
        "note_refund": "Remboursé {amount} {currency}.", "note_mandate": "Mandat révoqué.",
        "sys_action": "Action {action} approuvée par {agent}. {note}", "sys_closed": "Clôturé manuellement par {agent}.",
        "lang_name": "French", "hint": "", "ts": "french",
        "questions": ["Combien y a-t-il de paiements ?", "Combien de paiements ont échoué ou ont été retournés ?", "Combien de prélèvements par agence ?"],
    },
    "it": {
        "business": ["Atlas Logistica", "Meridiana Alimentari", "Solaris Energia", "Tessili del Nord", "Orbita Software", "Hotel della Costa",
                     "Vetta Motori", "Aurora Farma", "Vini del Raccolto", "Tecnova", "Brezza Distribuzione", "Pietra Angolare Costruzioni"],
        "suppliers": ["Cartoleria Forniture", "Ufficio Facile", "Hosting Cloud", "Pulizie Pro Servizi", "Trasporti Rapidi", "Studio Contabile Associati"],
        "creditors": ["Fornitore di energia", "Operatore mobile", "Gruppo assicurativo", "Servizi idrici", "Palestra Fitness Club", "Servizio di streaming",
                      "Provider banda larga", "Rete gas"],
        "debtors": ["Studio Dentistico Alba", "Ferramenta Moya", "Bar della Piazza", "Scuola Guida Strada", "Scuola San Giuseppe", "Panificio Grano d'Oro"],
        "months": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"],
        "scenarios": IT_SCENARIOS, "res": IT_RES,
        "payroll": "Stipendi {month} · {name}",
        "reply": 'Gentile {name}, grazie per averci contattato riguardo a "{subject}". {resolution}',
        "fee_label": "Rimborso commissione bancaria", "refund_label": "Rimborso · {cp}",
        "note_retry": "Pagamento reinviato (in sospeso).",
        "note_recall": "Richiamo richiesto; pagamento contrassegnato come restituito (DUPL).",
        "note_refund": "Rimborsati {amount} {currency}.", "note_mandate": "Mandato revocato.",
        "sys_action": "Azione {action} approvata da {agent}. {note}", "sys_closed": "Chiuso manualmente da {agent}.",
        "lang_name": "Italian", "hint": "", "ts": "italian",
        "questions": ["Quanti pagamenti ci sono?", "Quanti pagamenti sono falliti o sono stati restituiti?", "Quanti addebiti diretti per filiale?"],
    },
    "ar": {
        "business": MA_BUSINESS,
        "suppliers": ["مستلزمات الورق", "المكتب الحديث", "استضافة سحابية", "خدمات التنظيف المحترفة", "النقل السريع", "مكتب المحاسبة والشركاء"],
        "creditors": ["شركة الكهرباء", "شركة الاتصالات المتنقلة", "مجموعة التأمين", "خدمات المياه", "نادي فيتنس كلوب", "خدمة البث",
                      "مزود الإنترنت", "شبكة الغاز"],
        "debtors": ["عيادة الشروق لطب الأسنان", "مكتبة الحداد للأدوات", "مقهى الساحة", "مدرسة تعليم السياقة الطريق", "مدرسة النهضة", "مخبزة السنبلة الذهبية"],
        "months": MA_MONTHS,
        "scenarios": AR_SCENARIOS, "res": AR_RES,
        "payroll": "رواتب {month} · {name}",
        "reply": 'السيد(ة) {name} المحترم(ة)، شكراً لتواصلكم معنا بخصوص «{subject}». {resolution}',
        "fee_label": "استرجاع عمولة بنكية", "refund_label": "استرجاع · {cp}",
        "note_retry": "تمت إعادة إرسال الدفعة (قيد المعالجة).",
        "note_recall": "تم طلب الاسترجاع؛ تم وسم الدفعة كمُرجَعة (DUPL).",
        "note_refund": "تم استرجاع {amount} {currency}.", "note_mandate": "تم إلغاء التفويض.",
        "sys_action": "تمت الموافقة على الإجراء {action} من طرف {agent}. {note}", "sys_closed": "تم الإغلاق يدوياً من طرف {agent}.",
        "lang_name": "Modern Standard Arabic", "ts": "simple",
        "hint": "Customers in Morocco may also write in Moroccan Darija or in French; answer in the language the customer used.",
        "questions": ["كم عدد الدفعات؟", "كم دفعة فشلت أو أُرجعت؟", "كم عدد الخصومات المباشرة لكل فرع؟"],
    },
    "dr": {
        "business": MA_BUSINESS,
        "suppliers": ["عبدو للورق", "مكتب ديبو", "هوستينغ كلاود", "نظافة برو", "النقل السريع", "مكتب المحاسبة"],
        "creditors": ["شركة الضو", "شركة التليفون", "شركة التأمين", "شركة الما", "نادي الرياضة فيتنس كلوب", "خدمة الستريمينغ",
                      "شركة الانترنيت", "شبكة الغاز"],
        "debtors": ["عيادة الشروق للأسنان", "حانوت الحداد", "قهوة الساحة", "مدرسة السياقة الطريق", "مدرسة النهضة", "مخبزة السنبلة الذهبية"],
        "months": MA_MONTHS,
        "scenarios": DR_SCENARIOS, "res": DR_RES,
        "payroll": "الأجور ديال {month} · {name}",
        "reply": 'السلام {name}، شكرا على التواصل معانا بخصوص «{subject}». {resolution}',
        "fee_label": "رجوع العمولة البنكية", "refund_label": "رجوع الفلوس · {cp}",
        "note_retry": "الخلاص تعاود تصيفط (فالانتظار).",
        "note_recall": "تطلب الاسترجاع؛ الخلاص تعلم بلي رجع (DUPL).",
        "note_refund": "رجعنا {amount} {currency}.", "note_mandate": "التفويض تلغى.",
        "sys_action": "الإجراء {action} وافق عليه {agent}. {note}", "sys_closed": "تسد يدويا من طرف {agent}.",
        "lang_name": "Moroccan Arabic (Darija)", "ts": "simple",
        "hint": "Write in Darija using Arabic script, the way Moroccans speak; if the customer writes in French or Modern Standard Arabic, answer in that language.",
        "questions": ["شحال من خلاص كاين؟", "شحال من خلاص فشل ولا رجع؟", "شحال من خصم مباشر فكل فرع؟"],
    },
}
