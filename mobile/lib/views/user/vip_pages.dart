import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:provider/provider.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../../controllers/app_controller.dart';
import '../../core/api.dart';
import '../../core/format.dart';
import '../../models/models.dart';
import '../../theme/app_theme.dart';
import '../../widgets/widgets.dart';

String vipStatusLabel(VipOperation operation) {
  switch (operation.status) {
    case 'pin_required':
      return 'Code PIN requis';
    case 'pending':
      return 'En attente';
    case 'delivering':
      return 'En cours de livraison';
    case 'completed':
      return 'Terminée';
    default:
      return operation.status;
  }
}

class VipHubPage extends StatelessWidget {
  const VipHubPage({super.key});

  @override
  Widget build(BuildContext context) {
    final controller = context.watch<AppController>();
    final phone = controller.vipPrimaryPhone;
    return Scaffold(
      backgroundColor: const Color(0xFFFFFBF3),
      appBar: AppBar(
        title: const Text('VIP'),
        backgroundColor: const Color(0xFFFFFBF3),
        foregroundColor: AppColors.vipInk,
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          Container(
            padding: const EdgeInsets.fromLTRB(18, 18, 18, 16),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(24),
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [AppColors.vipDeep, AppColors.vipBronze, Color(0xFF1C1408)],
              ),
              border: Border.all(color: AppColors.vipGold, width: 1.3),
              boxShadow: const [BoxShadow(color: Color(0x44C9A227), blurRadius: 20, offset: Offset(0, 8))],
            ),
            child: const Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Service VIP', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: AppColors.vipGold)),
                SizedBox(height: 6),
                Text(
                  'Déposez ou retirez de l’argent. Un livreur Fast-Cash se déplace chez vous.',
                  style: TextStyle(color: Color(0xE6FFF6DE), height: 1.35),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          SoftCard(
            color: AppColors.vipCream,
            child: Row(
              children: [
                const Icon(Icons.smartphone_rounded, color: AppColors.vipGoldDeep),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text('Numéro principal', style: TextStyle(color: AppColors.muted, fontSize: 12)),
                    Text(formatPhone(phone?.phone ?? ''), style: const TextStyle(fontWeight: FontWeight.w800, color: AppColors.vipInk)),
                  ]),
                ),
                if (phone != null) NetworkBadge(network: phone.network, label: phone.networkLabel),
              ],
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: _VipAction(
                  icon: Icons.arrow_downward_rounded,
                  label: 'Retrait',
                  hint: 'Recevoir de l’argent',
                  onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const VipAmountPage(type: 'withdrawal'))),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _VipAction(
                  icon: Icons.arrow_upward_rounded,
                  label: 'Dépôt',
                  hint: 'Remettre de l’argent',
                  onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const VipAmountPage(type: 'deposit'))),
                ),
              ),
            ],
          ),
          const SizedBox(height: 20),
          const Text('Mes transactions VIP', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: AppColors.night)),
          const SizedBox(height: 10),
          if (controller.vipOperations.isEmpty)
            const SoftCard(child: Text('Aucune demande VIP pour le moment.', style: TextStyle(color: AppColors.muted)))
          else
            ...controller.vipOperations.map(
              (operation) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: SoftCard(
                  onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => VipTicketPage(operation: operation))),
                  child: _VipTile(operation: operation),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class VipAmountPage extends StatefulWidget {
  const VipAmountPage({super.key, required this.type});
  final String type;

  @override
  State<VipAmountPage> createState() => _VipAmountPageState();
}

class _VipAmountPageState extends State<VipAmountPage> {
  final amount = TextEditingController();
  String currency = 'USD';
  bool busy = false;

  bool get isWithdrawal => widget.type == 'withdrawal';

  @override
  void dispose() {
    amount.dispose();
    super.dispose();
  }

  double? get value {
    final parsed = double.tryParse(amount.text.replaceAll(',', '.').replaceAll(' ', ''));
    if (parsed == null || parsed <= 0) return null;
    if (currency == 'USD' && parsed < 1) return null;
    if (currency == 'CDF' && parsed < 1000) return null;
    return parsed;
  }

  Future<void> _submit() async {
    final controller = context.read<AppController>();
    if (controller.vipPrimaryPhone == null) {
      throw ApiException('Ajoutez un numéro principal avant une opération VIP.');
    }
    if (value == null) {
      throw ApiException(currency == 'USD' ? 'Montant minimum : 1 USD.' : 'Montant minimum : 1 000 CDF.');
    }
    setState(() => busy = true);
    try {
      final created = await controller.createVipOperation(type: widget.type, amount: value!, currency: currency);
      if (!mounted) return;
      if (isWithdrawal) {
        await showVipPinDialog(context, created);
        if (!mounted) return;
        final live = context.read<AppController>().vipById(created.id) ?? created;
        if (live.status == 'pin_required') {
          Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => VipTicketPage(operation: live)));
        }
        return;
      }
      await showDialog<void>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: const Text('Dépôt accepté', style: TextStyle(fontWeight: FontWeight.w800)),
          content: Text(
            'Votre dépôt de ${formatMoney(created.amount, created.currency)} a été reçu. Une personne envoyée par l’entreprise arrivera dans un instant, veuillez patienter.',
            style: const TextStyle(height: 1.4),
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext),
              style: FilledButton.styleFrom(backgroundColor: AppColors.brand),
              child: const Text('OK'),
            ),
          ],
        ),
      );
      if (!mounted) return;
      Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => VipTicketPage(operation: created)));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final phone = context.watch<AppController>().vipPrimaryPhone;
    return Scaffold(
      appBar: AppBar(title: Text(isWithdrawal ? 'Retrait VIP' : 'Dépôt VIP')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          SoftCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Numéro et opérateur', style: TextStyle(color: AppColors.muted, fontSize: 12)),
              const SizedBox(height: 6),
              Row(children: [
                Expanded(child: Text(formatPhone(phone?.phone ?? ''), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18))),
                if (phone != null) NetworkBadge(network: phone.network, label: phone.networkLabel),
              ]),
              const SizedBox(height: 4),
              const Text('Le numéro principal de votre compte est utilisé automatiquement.', style: TextStyle(color: AppColors.muted, fontSize: 12)),
            ]),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: amount,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Montant',
              filled: true,
              fillColor: AppColors.mist,
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
            ),
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 12),
          Row(children: [
            ChoiceChip(label: const Text('USD'), selected: currency == 'USD', onSelected: (_) => setState(() => currency = 'USD')),
            const SizedBox(width: 8),
            ChoiceChip(label: const Text('CDF'), selected: currency == 'CDF', onSelected: (_) => setState(() => currency = 'CDF')),
          ]),
          const SizedBox(height: 20),
          PrimaryButton(
            label: isWithdrawal ? 'Retirer l’argent' : 'Déposer l’argent',
            busy: busy,
            onPressed: busy ? null : () => runAction(context, _submit),
          ),
        ],
      ),
    );
  }
}

Future<void> showVipPinDialog(BuildContext context, VipOperation operation) {
  final pin = TextEditingController();
  var busy = false;
  return showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (dialogContext) {
      return StatefulBuilder(
        builder: (dialogContext, setLocal) {
          return Dialog(
            backgroundColor: Colors.white,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(22, 22, 22, 16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Autoriser le retrait', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppColors.night)),
                  const SizedBox(height: 6),
                  const Text('Saisissez les 4 chiffres de votre code PIN. En simulation, le code est accepté.', style: TextStyle(color: AppColors.muted, height: 1.35)),
                  const SizedBox(height: 12),
                  Text('Montant : ${formatMoney(operation.amount, operation.currency)}', style: const TextStyle(fontWeight: FontWeight.w800)),
                  Text('Numéro : ${formatPhone(operation.phone)}', style: const TextStyle(color: AppColors.muted)),
                  const SizedBox(height: 12),
                  TextField(
                    controller: pin,
                    autofocus: true,
                    obscureText: true,
                    keyboardType: TextInputType.number,
                    inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(4)],
                    decoration: InputDecoration(
                      labelText: 'Code PIN à 4 chiffres',
                      filled: true,
                      fillColor: AppColors.mist,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Row(children: [
                    Expanded(child: TextButton(onPressed: busy ? null : () => Navigator.pop(dialogContext), child: const Text('Plus tard'))),
                    const SizedBox(width: 8),
                    Expanded(
                      child: PrimaryButton(
                        label: 'Confirmer',
                        busy: busy,
                        onPressed: busy
                            ? null
                            : () async {
                                if (pin.text.length != 4) {
                                  ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Saisissez les 4 chiffres du code PIN.'), backgroundColor: AppColors.danger));
                                  return;
                                }
                                setLocal(() => busy = true);
                                try {
                                  final updated = await context.read<AppController>().authorizeVip(operation.id, pin.text);
                                  if (dialogContext.mounted) Navigator.pop(dialogContext);
                                  if (!context.mounted) return;
                                  await showDialog<void>(
                                    context: context,
                                    builder: (okContext) => AlertDialog(
                                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                                      title: const Text('Retrait accepté', style: TextStyle(fontWeight: FontWeight.w800)),
                                      content: Text(
                                        'Votre retrait de ${formatMoney(updated.amount, updated.currency)} a été accepté. Patientez : une équipe vous apportera votre argent.',
                                        style: const TextStyle(height: 1.4),
                                      ),
                                      actions: [
                                        FilledButton(
                                          onPressed: () => Navigator.pop(okContext),
                                          style: FilledButton.styleFrom(backgroundColor: AppColors.brand),
                                          child: const Text('OK'),
                                        ),
                                      ],
                                    ),
                                  );
                                  if (!context.mounted) return;
                                  Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => VipTicketPage(operation: updated)));
                                } catch (error) {
                                  if (dialogContext.mounted) setLocal(() => busy = false);
                                  if (!context.mounted) return;
                                  final message = error is ApiException ? error.message : 'L’autorisation a échoué.';
                                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message), backgroundColor: AppColors.danger));
                                }
                              },
                      ),
                    ),
                  ]),
                ],
              ),
            ),
          );
        },
      );
    },
  ).whenComplete(pin.dispose);
}

class VipTicketPage extends StatefulWidget {
  const VipTicketPage({super.key, required this.operation, this.celebrate = false});
  final VipOperation operation;
  final bool celebrate;

  @override
  State<VipTicketPage> createState() => _VipTicketPageState();
}

class _VipTicketPageState extends State<VipTicketPage> {
  bool _ratingPrompted = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      await context.read<AppController>().refreshLight();
      if (!mounted) return;
      if (widget.celebrate) {
        final live = context.read<AppController>().vipById(widget.operation.id) ?? widget.operation;
        final msg = live.isWithdrawal ? 'Retrait VIP terminé avec succès.' : 'Dépôt VIP terminé avec succès.';
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg), backgroundColor: AppColors.night));
      }
      _maybeRate();
    });
  }

  Future<void> _maybeRate() async {
    if (_ratingPrompted) return;
    final live = context.read<AppController>().vipById(widget.operation.id) ?? widget.operation;
    if (live.status != 'completed' || live.ratingStars != null) return;
    _ratingPrompted = true;
    await showVipRatingDialog(context, live);
  }

  @override
  Widget build(BuildContext context) {
    final live = context.watch<AppController>().vipById(widget.operation.id) ?? widget.operation;
    final title = live.isWithdrawal ? 'Retrait VIP' : 'Dépôt VIP';
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          SoftCard(
            color: live.status == 'completed' ? AppColors.mintSoft : AppColors.brandSoft,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(vipStatusLabel(live), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18, color: AppColors.night)),
              const SizedBox(height: 6),
              Text(formatMoney(live.amount, live.currency), style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w800, color: AppColors.brand)),
              const SizedBox(height: 6),
              Text('${formatPhone(live.phone)} · ${live.networkLabel}', style: const TextStyle(color: AppColors.muted)),
              Text(live.reference, style: const TextStyle(color: AppColors.muted)),
              if (live.deliveryName.isNotEmpty) Text('Livreur : ${live.deliveryName}', style: const TextStyle(color: AppColors.muted)),
            ]),
          ),
          if (live.status == 'pin_required') ...[
            const SizedBox(height: 16),
            PrimaryButton(label: 'Saisir le code PIN', icon: Icons.lock_outline_rounded, onPressed: () => showVipPinDialog(context, live)),
          ],
          if (live.status == 'pending') ...[
            const SizedBox(height: 16),
            SoftCard(
              child: Text(
                live.isWithdrawal
                    ? 'Votre retrait a été accepté. Patientez : une équipe vous apportera votre argent.'
                    : 'Votre dépôt a été reçu. Une personne de l’entreprise arrivera dans un instant, veuillez patienter.',
                style: const TextStyle(height: 1.4),
              ),
            ),
          ],
          if (live.canShowTicket) ...[
            const SizedBox(height: 18),
            const Text('Présentez ce ticket au livreur', textAlign: TextAlign.center, style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
            const SizedBox(height: 12),
            Center(
              child: QrImageView(
                data: live.tokenCode ?? live.reference,
                size: 220,
                eyeStyle: const QrEyeStyle(eyeShape: QrEyeShape.square, color: AppColors.night),
                dataModuleStyle: const QrDataModuleStyle(dataModuleShape: QrDataModuleShape.square, color: AppColors.night),
              ),
            ),
            const SizedBox(height: 8),
            Text(live.tokenCode ?? live.reference, textAlign: TextAlign.center, style: const TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1.2)),
          ],
          if (live.status == 'completed') ...[
            const SizedBox(height: 16),
            SoftCard(
              color: AppColors.mintSoft,
              child: Text(
                live.isWithdrawal ? 'Le retrait a été livré. Merci.' : 'Le dépôt a été confirmé. Merci.',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
            ),
            if (live.ratingStars == null) ...[
              const SizedBox(height: 12),
              PrimaryButton(label: 'Noter la livraison', icon: Icons.star_rounded, onPressed: () => showVipRatingDialog(context, live)),
            ],
          ],
        ],
      ),
    );
  }
}

Future<void> showVipRatingDialog(BuildContext context, VipOperation operation) {
  var stars = 5;
  var busy = false;
  return showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (dialogContext) {
      return StatefulBuilder(
        builder: (dialogContext, setLocal) {
          return Dialog(
            backgroundColor: Colors.white,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(22, 22, 22, 16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text('Noter la livraison', textAlign: TextAlign.center, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppColors.night)),
                  const SizedBox(height: 8),
                  Text(
                    'Le scan a réussi. Quelle note donnez-vous à ${operation.deliveryName.isEmpty ? 'la livraison' : operation.deliveryName} ?',
                    textAlign: TextAlign.center,
                    style: const TextStyle(color: AppColors.muted, height: 1.35),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: List.generate(5, (index) {
                      final selected = index < stars;
                      return IconButton(
                        onPressed: busy ? null : () => setLocal(() => stars = index + 1),
                        icon: Icon(selected ? Icons.star_rounded : Icons.star_outline_rounded, color: AppColors.brand, size: 36),
                      );
                    }),
                  ),
                  const SizedBox(height: 12),
                  PrimaryButton(
                    label: 'Valider la note',
                    busy: busy,
                    onPressed: busy
                        ? null
                        : () => runAction(dialogContext, () async {
                              setLocal(() => busy = true);
                              try {
                                await dialogContext.read<AppController>().rateVip(operation.id, stars);
                                if (dialogContext.mounted) Navigator.pop(dialogContext);
                              } catch (_) {
                                if (dialogContext.mounted) setLocal(() => busy = false);
                                rethrow;
                              }
                            }),
                  ),
                  TextButton(onPressed: busy ? null : () => Navigator.pop(dialogContext), child: const Text('Plus tard')),
                ],
              ),
            ),
          );
        },
      );
    },
  );
}

class DeliveryHubPage extends StatelessWidget {
  const DeliveryHubPage({super.key});

  @override
  Widget build(BuildContext context) {
    final jobs = context.watch<AppController>().deliveryJobs;
    final withdrawals = jobs.where((item) => item.isWithdrawal && item.status == 'delivering').length;
    final deposits = jobs.where((item) => !item.isWithdrawal && item.status == 'delivering').length;
    return Scaffold(
      appBar: AppBar(title: const Text('Livraison')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          const Text('Livraisons VIP', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: AppColors.night)),
          const SizedBox(height: 6),
          const Text('Retraits et dépôts à livrer chez les clients VIP.', style: TextStyle(color: AppColors.muted, height: 1.35)),
          const SizedBox(height: 16),
          SoftCard(
            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const DeliveryListPage(type: 'withdrawal'))),
            child: Row(children: [
              const CircleAvatar(backgroundColor: AppColors.brandSoft, child: Icon(Icons.arrow_downward_rounded, color: AppColors.brand)),
              const SizedBox(width: 12),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Text('Retrait', style: TextStyle(fontWeight: FontWeight.w800)),
                Text('$withdrawals livraison${withdrawals > 1 ? 's' : ''} en cours', style: const TextStyle(color: AppColors.muted, fontSize: 12)),
              ])),
              const Icon(Icons.chevron_right),
            ]),
          ),
          const SizedBox(height: 12),
          SoftCard(
            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const DeliveryListPage(type: 'deposit'))),
            child: Row(children: [
              const CircleAvatar(backgroundColor: AppColors.brandSoft, child: Icon(Icons.arrow_upward_rounded, color: AppColors.brand)),
              const SizedBox(width: 12),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Text('Dépôt', style: TextStyle(fontWeight: FontWeight.w800)),
                Text('$deposits livraison${deposits > 1 ? 's' : ''} en cours', style: const TextStyle(color: AppColors.muted, fontSize: 12)),
              ])),
              const Icon(Icons.chevron_right),
            ]),
          ),
        ],
      ),
    );
  }
}

class DeliveryListPage extends StatelessWidget {
  const DeliveryListPage({super.key, required this.type});
  final String type;

  @override
  Widget build(BuildContext context) {
    final jobs = context.watch<AppController>().deliveryJobs.where((item) => item.type == type).toList();
    final active = jobs.where((item) => item.status == 'delivering').toList();
    final done = jobs.where((item) => item.status == 'completed').toList();
    final title = type == 'withdrawal' ? 'Retraits à livrer' : 'Dépôts à livrer';
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          if (active.isEmpty && done.isEmpty)
            const SoftCard(child: Text('Aucune livraison pour le moment.', style: TextStyle(color: AppColors.muted)))
          else ...[
            ...active.map((operation) => Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: SoftCard(
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => DeliveryDetailPage(operation: operation))),
                    child: _VipTile(operation: operation, courier: true),
                  ),
                )),
            if (done.isNotEmpty) ...[
              const SizedBox(height: 8),
              const Text('Terminées', style: TextStyle(fontWeight: FontWeight.w800, color: AppColors.night)),
              const SizedBox(height: 10),
              ...done.map((operation) => Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: SoftCard(
                      onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => DeliveryDetailPage(operation: operation))),
                      child: _VipTile(operation: operation, courier: true),
                    ),
                  )),
            ],
          ],
        ],
      ),
    );
  }
}

class DeliveryDetailPage extends StatelessWidget {
  const DeliveryDetailPage({super.key, required this.operation});
  final VipOperation operation;

  @override
  Widget build(BuildContext context) {
    final live = context.watch<AppController>().vipById(operation.id) ?? operation;
    return Scaffold(
      appBar: AppBar(title: Text(live.isWithdrawal ? 'Retrait VIP' : 'Dépôt VIP')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          SoftCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(live.userName, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppColors.night)),
              const SizedBox(height: 6),
              Text(formatMoney(live.amount, live.currency), style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: AppColors.brand)),
              const SizedBox(height: 8),
              Text('${formatPhone(live.phone)} · ${live.networkLabel}'),
              Text(live.reference, style: const TextStyle(color: AppColors.muted)),
              const SizedBox(height: 6),
              Text(vipStatusLabel(live), style: const TextStyle(fontWeight: FontWeight.w700)),
            ]),
          ),
          const SizedBox(height: 16),
          if (live.status == 'delivering')
            PrimaryButton(
              label: live.isWithdrawal ? 'Scanner le QR du client' : 'Scanner le QR pour confirmer le dépôt',
              icon: Icons.qr_code_scanner_rounded,
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => DeliveryScanPage(expected: live))),
            )
          else
            const SoftCard(color: AppColors.mintSoft, child: Text('Cette livraison est terminée.', style: TextStyle(fontWeight: FontWeight.w700))),
        ],
      ),
    );
  }
}

class DeliveryScanPage extends StatefulWidget {
  const DeliveryScanPage({super.key, required this.expected});
  final VipOperation expected;

  @override
  State<DeliveryScanPage> createState() => _DeliveryScanPageState();
}

class _DeliveryScanPageState extends State<DeliveryScanPage> {
  final MobileScannerController camera = MobileScannerController(detectionSpeed: DetectionSpeed.normal, facing: CameraFacing.back);
  final code = TextEditingController();
  bool busy = false;
  String? lastScanned;

  @override
  void dispose() {
    camera.dispose();
    code.dispose();
    super.dispose();
  }

  Future<void> _onDetect(BarcodeCapture capture) async {
    if (busy) return;
    final value = capture.barcodes.map((item) => item.rawValue?.trim()).whereType<String>().firstWhere((item) => item.isNotEmpty, orElse: () => '');
    if (value.isEmpty || value == lastScanned) return;
    await _redeem(value);
  }

  Future<void> _redeem(String raw) async {
    if (busy) return;
    final normalized = raw.trim().toUpperCase();
    if (normalized.isEmpty) return;
    setState(() {
      busy = true;
      lastScanned = normalized;
    });
    try {
      await camera.stop();
      if (!mounted) return;
      final completed = await context.read<AppController>().redeemVipToken(normalized);
      if (!mounted) return;
      final success = completed.isWithdrawal ? 'Retrait réussi' : 'Dépôt réussi';
      await showDialog<void>(
        context: context,
        barrierDismissible: false,
        builder: (dialogContext) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: Text(success, style: const TextStyle(fontWeight: FontWeight.w800, color: AppColors.mint)),
          content: Text(
            '${completed.userName}\n${formatMoney(completed.amount, completed.currency)}\n${completed.reference}',
            style: const TextStyle(height: 1.4),
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext),
              style: FilledButton.styleFrom(backgroundColor: AppColors.brand),
              child: const Text('OK'),
            ),
          ],
        ),
      );
      if (mounted) Navigator.pop(context);
    } catch (error) {
      lastScanned = null;
      if (!mounted) return;
      final message = error is ApiException ? error.message : 'Scan impossible.';
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message), backgroundColor: AppColors.danger));
      await camera.start();
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Scanner le ticket VIP')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          Text(
            widget.expected.isWithdrawal
                ? 'Scannez le QR du client pour confirmer le retrait.'
                : 'Scannez le QR du client pour confirmer le dépôt.',
            style: const TextStyle(color: AppColors.muted, height: 1.35),
          ),
          const SizedBox(height: 14),
          ClipRRect(
            borderRadius: BorderRadius.circular(22),
            child: SizedBox(
              height: 280,
              child: Stack(fit: StackFit.expand, children: [
                MobileScanner(controller: camera, onDetect: _onDetect),
                if (busy)
                  ColoredBox(
                    color: Colors.black.withValues(alpha: 0.45),
                    child: const Center(child: CircularProgressIndicator(color: Colors.white)),
                  ),
              ]),
            ),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: code,
            textCapitalization: TextCapitalization.characters,
            decoration: InputDecoration(
              labelText: 'Ou saisir le code du ticket',
              filled: true,
              fillColor: AppColors.mist,
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
            ),
          ),
          const SizedBox(height: 12),
          PrimaryButton(label: 'Valider le code', busy: busy, onPressed: busy ? null : () => _redeem(code.text)),
        ],
      ),
    );
  }
}

class _VipTile extends StatelessWidget {
  const _VipTile({required this.operation, this.courier = false});
  final VipOperation operation;
  final bool courier;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        CircleAvatar(
          backgroundColor: AppColors.vipSoft,
          child: Icon(operation.isWithdrawal ? Icons.arrow_downward_rounded : Icons.arrow_upward_rounded, color: AppColors.vipGoldDeep),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(
              courier ? operation.userName : (operation.isWithdrawal ? 'Retrait VIP' : 'Dépôt VIP'),
              style: const TextStyle(fontWeight: FontWeight.w800),
            ),
            Text(
              '${formatMoney(operation.amount, operation.currency)} · ${vipStatusLabel(operation)}',
              style: const TextStyle(color: AppColors.muted, fontSize: 12),
            ),
          ]),
        ),
        const Icon(Icons.chevron_right, color: AppColors.muted),
      ],
    );
  }
}

class _VipAction extends StatelessWidget {
  const _VipAction({required this.icon, required this.label, required this.hint, required this.onTap});
  final IconData icon;
  final String label;
  final String hint;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(22),
        onTap: onTap,
        child: Ink(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(22),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFF3D98A), AppColors.vipGoldDeep],
            ),
            boxShadow: const [BoxShadow(color: Color(0x44C9A227), blurRadius: 16, offset: Offset(0, 8))],
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 44,
                  height: 44,
                  decoration: const BoxDecoration(color: Color(0x331A1408), shape: BoxShape.circle),
                  child: Icon(icon, color: AppColors.vipInk, size: 26),
                ),
                const SizedBox(height: 12),
                Text(label, style: const TextStyle(color: AppColors.vipInk, fontWeight: FontWeight.w800, fontSize: 18)),
                const SizedBox(height: 2),
                Text(hint, style: const TextStyle(color: Color(0xCC1A1408), fontSize: 12)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
