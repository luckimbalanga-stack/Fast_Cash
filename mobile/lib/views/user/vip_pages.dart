import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:provider/provider.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../controllers/app_controller.dart';
import '../../core/api.dart';
import '../../core/format.dart';
import '../../models/models.dart';
import '../../theme/app_theme.dart';
import '../../widgets/widgets.dart';

const _vipOperators = [
  ('orange', 'Orange Money'),
  ('airtel', 'Airtel Money'),
  ('mpesa', 'M-Pesa'),
  ('afrimoney', 'AfriMoney'),
];

String vipStatusLabel(VipOperation operation) {
  switch (operation.status) {
    case 'pin_required':
    case 'withdrawal_requested':
      return 'Retrait demandé';
    case 'user_confirmed':
      return 'Retrait confirmé';
    case 'pending':
      return operation.isWithdrawal ? 'En attente' : 'Dépôt demandé';
    case 'receiver_assigned':
      return 'Receveur en cours';
    case 'deposit_in_progress':
      return 'Dépôt en cours';
    case 'delivering':
      return operation.isWithdrawal ? 'Livraison en cours' : 'Receveur en cours';
    case 'completed':
      return operation.isWithdrawal ? 'Livraison terminée' : 'Dépôt effectué';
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
                  onTap: () async {
                    await controller.refreshSettings();
                    if (!context.mounted) return;
                    if (!controller.settings.anyServiceEnabled(vip: true, type: 'withdrawal')) {
                      await showServiceUnavailableDialog(
                        context,
                        controller.settings.unavailableServiceMessage(vip: true, type: 'withdrawal'),
                      );
                      return;
                    }
                    Navigator.push(context, MaterialPageRoute(builder: (_) => const VipAmountPage(type: 'withdrawal')));
                  },
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _VipAction(
                  icon: Icons.arrow_upward_rounded,
                  label: 'Dépôt',
                  hint: 'Remettre de l’argent',
                  onTap: () async {
                    await controller.refreshSettings();
                    if (!context.mounted) return;
                    if (!controller.settings.anyServiceEnabled(vip: true, type: 'deposit')) {
                      await showServiceUnavailableDialog(
                        context,
                        controller.settings.unavailableServiceMessage(vip: true, type: 'deposit'),
                      );
                      return;
                    }
                    Navigator.push(context, MaterialPageRoute(builder: (_) => const VipAmountPage(type: 'deposit')));
                  },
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
  final locationRef = TextEditingController();
  String currency = 'USD';
  String operator = 'orange';
  bool busy = false;
  bool operatorReady = false;

  bool get isWithdrawal => widget.type == 'withdrawal';

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (operatorReady) return;
    operatorReady = true;
    final phone = context.read<AppController>().vipPrimaryPhone ?? context.read<AppController>().activePhone;
    if (phone != null) operator = phone.network;
    final settings = context.read<AppController>().settings;
    if (!settings.serviceEnabled(vip: true, type: widget.type, currency: currency)) {
      currency = settings.serviceEnabled(vip: true, type: widget.type, currency: 'CDF') ? 'CDF' : 'USD';
    }
  }

  PhoneNumber? get _selectedPhone {
    final numbers = context.read<AppController>().user?.numbers ?? const <PhoneNumber>[];
    for (final number in numbers) {
      if (number.verified && number.network == operator) return number;
    }
    return null;
  }

  String get _operatorLabel {
    for (final item in _vipOperators) {
      if (item.$1 == operator) return item.$2;
    }
    return operator;
  }

  @override
  void dispose() {
    amount.dispose();
    locationRef.dispose();
    super.dispose();
  }

  double? get value {
    final parsed = double.tryParse(amount.text.replaceAll(',', '.').replaceAll(' ', ''));
    if (parsed == null || parsed <= 0) return null;
    final settings = context.read<AppController>().settings;
    if (isWithdrawal) {
      if (parsed < settings.vipMinWithdrawal(currency)) return null;
    } else {
      if (currency == 'USD' && parsed < 1) return null;
      if (currency == 'CDF' && parsed < 1000) return null;
    }
    return parsed;
  }

  Future<void> _submit() async {
    final controller = context.read<AppController>();
    final phone = _selectedPhone;
    if (phone == null) {
      throw ApiException('Ajoutez un numéro $_operatorLabel vérifié pour continuer.');
    }
    await controller.refreshSettings();
    if (!mounted) return;
    if (!controller.settings.serviceEnabled(vip: true, type: widget.type, currency: currency)) {
      await showServiceUnavailableDialog(
        context,
        controller.settings.unavailableServiceMessage(vip: true, type: widget.type, currency: currency),
      );
      return;
    }
    if (value == null) {
      if (isWithdrawal) {
        final minimum = controller.settings.vipMinWithdrawal(currency);
        throw ApiException('Montant minimum de retrait VIP : ${formatMoney(minimum, currency)}.');
      }
      throw ApiException(currency == 'USD' ? 'Montant minimum : 1 USD.' : 'Montant minimum : 1 000 CDF.');
    }
    if (!isWithdrawal && locationRef.text.trim().length < 2) {
      throw ApiException('Indiquez une référence de position.');
    }
    final confirmed = await _confirmFees(phone);
    if (!confirmed || !mounted) return;
    setState(() => busy = true);
    try {
      double? lat;
      double? lng;
      if (!isWithdrawal) {
        final position = await _vipPosition();
        lat = position.$1;
        lng = position.$2;
      }
      final created = await controller.createVipOperation(
        type: widget.type,
        amount: value!,
        currency: currency,
        network: operator,
        feesConfirmed: true,
        locationRef: isWithdrawal ? null : locationRef.text.trim(),
        lat: lat,
        lng: lng,
      );
      if (!mounted) return;
      if (isWithdrawal) {
        await _showWithdrawalInstructions(created);
        if (!mounted) return;
        Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => VipTicketPage(operation: created)));
        return;
      }
      await showDialog<void>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
          title: const Text('Dépôt demandé', style: TextStyle(fontWeight: FontWeight.w800)),
          content: Text(
            'Votre dépôt de ${formatMoney(created.amount, created.currency)} a été reçu. Présentez votre ticket au receveur. Une personne de l’entreprise arrivera dans un instant.',
            style: const TextStyle(height: 1.4),
          ),
          actions: [
            FilledButton(
              onPressed: () => Navigator.pop(dialogContext),
              style: FilledButton.styleFrom(backgroundColor: AppColors.brand),
              child: const Text('Voir le ticket'),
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

  Future<bool> _confirmFees(PhoneNumber phone) async {
    final settings = context.read<AppController>().settings;
    final fee = settings.vipServiceFee(currency);
    final paid = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (dialogContext) {
        return AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
          title: const Text('Frais de services', style: TextStyle(fontWeight: FontWeight.w800, color: AppColors.night)),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                isWithdrawal ? 'Vérifiez les informations avant de lancer le retrait.' : 'Vérifiez les informations avant de lancer le dépôt.',
                style: const TextStyle(color: AppColors.muted, height: 1.35),
              ),
              const SizedBox(height: 12),
              Text('Numéro : ${formatPhone(phone.phone)}', style: const TextStyle(fontWeight: FontWeight.w700)),
              Text('Opérateur : ${phone.networkLabel.isEmpty ? _operatorLabel : phone.networkLabel}'),
              Text('Montant : ${formatMoney(value!, currency)}', style: const TextStyle(fontWeight: FontWeight.w800)),
              Text('Frais de services : ${formatMoney(fee, currency)}', style: const TextStyle(fontWeight: FontWeight.w800)),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(dialogContext, false), child: const Text('Annuler')),
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, true),
              child: const Text('Confirmer le paiement', style: TextStyle(fontWeight: FontWeight.w800, color: AppColors.brand)),
            ),
          ],
        );
      },
    );
    return paid == true;
  }

  Future<void> _showWithdrawalInstructions(VipOperation operation) {
    return showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Effectuez le retrait', style: TextStyle(fontWeight: FontWeight.w800)),
        content: Text(
          'Faites le retrait de ${formatMoney(operation.amount, operation.currency)} sur le numéro ${formatPhone(operation.companyPhone)} au nom de ${operation.companyName}. Quand c’est fait, ouvrez la notification et confirmez.',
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
  }

  @override
  Widget build(BuildContext context) {
    final phone = _selectedPhone;
    return Scaffold(
      appBar: AppBar(title: Text(isWithdrawal ? 'Retrait VIP' : 'Dépôt VIP')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        children: [
          SoftCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Numéro et opérateur', style: TextStyle(color: AppColors.muted, fontSize: 12)),
              const SizedBox(height: 6),
              DropdownButtonFormField<String>(
                key: ValueKey(operator),
                initialValue: operator,
                items: [
                  for (final item in _vipOperators) DropdownMenuItem(value: item.$1, child: Text(item.$2)),
                ],
                onChanged: (value) => setState(() => operator = value ?? operator),
                decoration: InputDecoration(filled: true, fillColor: AppColors.mist, border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none)),
              ),
              const SizedBox(height: 8),
              Text(formatPhone(phone?.phone ?? ''), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
              if (phone == null)
                const Padding(
                  padding: EdgeInsets.only(top: 6),
                  child: Text('Aucun numéro vérifié pour cet opérateur.', style: TextStyle(color: AppColors.danger, fontSize: 12)),
                ),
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
            ChoiceChip(
              label: const Text('USD'),
              selected: currency == 'USD',
              onSelected: (_) {
                final settings = context.read<AppController>().settings;
                if (!settings.serviceEnabled(vip: true, type: widget.type, currency: 'USD')) {
                  showServiceUnavailableDialog(
                    context,
                    settings.unavailableServiceMessage(vip: true, type: widget.type, currency: 'USD'),
                  );
                  return;
                }
                setState(() => currency = 'USD');
              },
            ),
            const SizedBox(width: 8),
            ChoiceChip(
              label: const Text('CDF'),
              selected: currency == 'CDF',
              onSelected: (_) {
                final settings = context.read<AppController>().settings;
                if (!settings.serviceEnabled(vip: true, type: widget.type, currency: 'CDF')) {
                  showServiceUnavailableDialog(
                    context,
                    settings.unavailableServiceMessage(vip: true, type: widget.type, currency: 'CDF'),
                  );
                  return;
                }
                setState(() => currency = 'CDF');
              },
            ),
          ]),
          if (isWithdrawal)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                'Montant minimum : ${formatMoney(context.watch<AppController>().settings.vipMinWithdrawal(currency), currency)}',
                style: const TextStyle(color: AppColors.muted, fontSize: 12),
              ),
            ),
          if (!isWithdrawal) ...[
            const SizedBox(height: 12),
            TextField(
              controller: locationRef,
              decoration: InputDecoration(
                labelText: 'Référence de localisation',
                hintText: 'Ex. Avenue du Commerce, près de la pharmacie',
                filled: true,
                fillColor: AppColors.mist,
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
              ),
            ),
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child: Text(
                'Votre position GPS sera enregistrée automatiquement pour le receveur.',
                style: TextStyle(color: AppColors.muted, fontSize: 12),
              ),
            ),
          ],
          const SizedBox(height: 20),
          PrimaryButton(
            label: isWithdrawal ? 'Lancer le retrait' : 'Déposer l’argent',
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
                  const Text('Saisissez les 4 chiffres de votre code PIN.', style: TextStyle(color: AppColors.muted, height: 1.35)),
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

Future<(double?, double?)> _vipPosition() async {
  try {
    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
    if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
      return (null, null);
    }
    final current = await Geolocator.getCurrentPosition().timeout(const Duration(seconds: 8));
    return (current.latitude, current.longitude);
  } catch (_) {
    return (null, null);
  }
}

Future<void> showVipConfirmDialog(BuildContext context, VipOperation operation) {
  final reference = TextEditingController();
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
                  const Text('Confirmer le retrait', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppColors.night)),
                  const SizedBox(height: 8),
                  const Text('Indiquez une référence de votre position. L’application enregistre aussi votre localisation.', style: TextStyle(color: AppColors.muted, height: 1.35)),
                  const SizedBox(height: 12),
                  TextField(
                    controller: reference,
                    decoration: InputDecoration(
                      labelText: 'Référence de position',
                      filled: true,
                      fillColor: AppColors.mist,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
                    ),
                  ),
                  const SizedBox(height: 16),
                  PrimaryButton(
                    label: 'Envoyer la confirmation',
                    busy: busy,
                    onPressed: busy
                        ? null
                        : () async {
                            if (reference.text.trim().length < 2) {
                              ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Indiquez une référence de position.'), backgroundColor: AppColors.danger));
                              return;
                            }
                            setLocal(() => busy = true);
                            try {
                              final controller = context.read<AppController>();
                              final position = await _vipPosition();
                              final updated = await controller.confirmVipWithdrawal(
                                    operation.id,
                                    locationRef: reference.text.trim(),
                                    lat: position.$1,
                                    lng: position.$2,
                                  );
                              if (dialogContext.mounted) Navigator.pop(dialogContext);
                              if (!context.mounted) return;
                              await showVipDeliveryWaitDialog(context, updated);
                              if (!context.mounted) return;
                              Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => VipTicketPage(operation: updated)));
                            } catch (error) {
                              if (dialogContext.mounted) setLocal(() => busy = false);
                              if (!context.mounted) return;
                              final message = error is ApiException ? error.message : 'La confirmation a échoué.';
                              ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message), backgroundColor: AppColors.danger));
                            }
                          },
                  ),
                  TextButton(onPressed: busy ? null : () => Navigator.pop(dialogContext), child: const Text('Plus tard')),
                ],
              ),
            ),
          );
        },
      );
    },
  ).whenComplete(reference.dispose);
}

Future<void> showVipDeliveryWaitDialog(BuildContext context, VipOperation operation) {
  return showDialog<void>(
    context: context,
    builder: (dialogContext) => AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
      title: const Text('Retrait en cours de livraison', style: TextStyle(fontWeight: FontWeight.w800)),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text('Votre retrait est en cours de livraison. Patientez, la vérification est en cours à notre niveau.', style: TextStyle(height: 1.4)),
          const SizedBox(height: 12),
          QrImageView(data: operation.tokenCode ?? operation.reference, size: 180),
          const SizedBox(height: 8),
          Text(operation.tokenCode ?? operation.reference, style: const TextStyle(fontWeight: FontWeight.w800)),
        ],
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
      _maybeRate();
    });
  }

  Future<void> _maybeRate() async {
    if (_ratingPrompted) return;
    final live = context.read<AppController>().vipById(widget.operation.id) ?? widget.operation;
    if (live.status != 'completed' || live.ratingStars != null) return;
    _ratingPrompted = true;
    if (!live.isWithdrawal) {
      await showVipFinishDialog(context, live);
      if (!mounted) return;
      await showVipRatingDialog(context, live);
      return;
    }
    await showVipRatingDialog(context, live);
    if (!mounted) return;
    await showVipFinishDialog(context, live);
  }

  @override
  Widget build(BuildContext context) {
    final live = context.watch<AppController>().vipById(widget.operation.id) ?? widget.operation;
    if (live.status == 'completed' && live.ratingStars == null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _maybeRate();
      });
    }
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
              if (live.serviceFee > 0) Text('Frais de services : ${formatMoney(live.serviceFee, live.currency)}', style: const TextStyle(color: AppColors.muted)),
              if (live.locationRef.isNotEmpty) Text('Position : ${live.locationRef}', style: const TextStyle(color: AppColors.muted)),
              if (live.deliveryName.isNotEmpty)
                Text('${live.isWithdrawal ? 'Livreur' : 'Receveur'} : ${live.deliveryName}', style: const TextStyle(color: AppColors.muted)),
            ]),
          ),
          if (live.status == 'pin_required') ...[
            const SizedBox(height: 16),
            PrimaryButton(label: 'Saisir le code PIN', icon: Icons.lock_outline_rounded, onPressed: () => showVipPinDialog(context, live)),
          ],
          if (live.status == 'withdrawal_requested') ...[
            const SizedBox(height: 16),
            SoftCard(
              child: Text(
                'Effectuez le retrait sur le numéro ${formatPhone(live.companyPhone)} au nom de ${live.companyName}. Quand c’est fait, confirmez ci-dessous.',
                style: const TextStyle(height: 1.4),
              ),
            ),
            const SizedBox(height: 12),
            PrimaryButton(label: 'J’ai fini le retrait', icon: Icons.check_circle_outline_rounded, onPressed: () => showVipConfirmDialog(context, live)),
          ],
          if (live.status == 'pending' && !live.isWithdrawal) ...[
            const SizedBox(height: 16),
            const SoftCard(
              child: Text(
                'Votre dépôt a été reçu. Présentez ce ticket au receveur dès son arrivée.',
                style: TextStyle(height: 1.4),
              ),
            ),
          ],
          if (live.isDepositCollecting) ...[
            const SizedBox(height: 16),
            SoftCard(
              child: Text(
                live.deliveryName.isEmpty
                    ? 'Un receveur arrive pour collecter votre dépôt. Présentez le ticket QR.'
                    : '${live.deliveryName} arrive pour collecter votre dépôt. Présentez le ticket QR.',
                style: const TextStyle(height: 1.4),
              ),
            ),
          ],
          if (live.status == 'deposit_in_progress') ...[
            const SizedBox(height: 16),
            const SoftCard(
              child: Text(
                'Le receveur a scanné votre ticket. Votre dépôt est en cours de traitement.',
                style: TextStyle(height: 1.4),
              ),
            ),
          ],
          if (live.status == 'user_confirmed' || (live.isWithdrawal && live.status == 'delivering')) ...[
            const SizedBox(height: 16),
            const SoftCard(
              child: Text(
                'Votre retrait est en cours de livraison. Patientez, la vérification est en cours à notre niveau.',
                style: TextStyle(height: 1.4),
              ),
            ),
          ],
          if (live.canShowTicket) ...[
            const SizedBox(height: 18),
            Text(
              live.isWithdrawal ? 'Présentez ce ticket au livreur' : 'Présentez ce ticket au receveur',
              textAlign: TextAlign.center,
              style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16),
            ),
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
              PrimaryButton(
                label: live.isWithdrawal ? 'Noter la livraison' : 'Noter le receveur',
                icon: Icons.star_rounded,
                onPressed: () => showVipRatingDialog(context, live),
              ),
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
  final comment = TextEditingController();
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
                  const Text('Noter le service', textAlign: TextAlign.center, style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppColors.night)),
                  const SizedBox(height: 8),
                  Text(
                    'Quelle note donnez-vous à ${operation.deliveryName.isEmpty ? (operation.isWithdrawal ? 'la livraison' : 'le receveur') : operation.deliveryName} ?',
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
                  TextField(
                    controller: comment,
                    maxLines: 3,
                    decoration: InputDecoration(
                      labelText: 'Commentaire',
                      filled: true,
                      fillColor: AppColors.mist,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(16), borderSide: BorderSide.none),
                    ),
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
                                await dialogContext.read<AppController>().rateVip(operation.id, stars, comment: comment.text.trim());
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
  ).whenComplete(comment.dispose);
}

Future<void> showVipFinishDialog(BuildContext context, VipOperation operation) {
  return showDialog<void>(
    context: context,
    builder: (dialogContext) => AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      title: const Text('Transaction terminée', style: TextStyle(fontWeight: FontWeight.w800)),
      content: Text(
        operation.isWithdrawal ? 'Votre retrait VIP est terminé. Merci.' : 'Votre dépôt VIP est terminé. Merci.',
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
}

class DeliveryHubPage extends StatelessWidget {
  const DeliveryHubPage({super.key});

  @override
  Widget build(BuildContext context) {
    final jobs = context.watch<AppController>().deliveryJobs;
    final withdrawals = jobs.where((item) => item.isWithdrawal && item.status == 'delivering').length;
    final deposits = jobs.where((item) => item.isDepositCollecting || item.status == 'deposit_in_progress').length;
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
                const Text('Dépôt · Receveur', style: TextStyle(fontWeight: FontWeight.w800)),
                Text('$deposits collecte${deposits > 1 ? 's' : ''} en cours', style: const TextStyle(color: AppColors.muted, fontSize: 12)),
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
    final active = jobs.where((item) => item.status == 'delivering' || item.status == 'receiver_assigned' || item.status == 'deposit_in_progress').toList();
    final done = jobs.where((item) => item.status == 'completed').toList();
    final title = type == 'withdrawal' ? 'Retraits à livrer' : 'Dépôts à collecter';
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
              if (live.locationRef.isNotEmpty) Text('Position : ${live.locationRef}', style: const TextStyle(color: AppColors.muted)),
              const SizedBox(height: 6),
              Text(vipStatusLabel(live), style: const TextStyle(fontWeight: FontWeight.w700)),
              if (live.ratingStars != null) Text('Note : ${live.ratingStars}/5${live.ratingComment.isEmpty ? '' : ' · ${live.ratingComment}'}'),
            ]),
          ),
          if (live.lat != null && live.lng != null) ...[
            const SizedBox(height: 12),
            PrimaryButton(
              label: 'Ouvrir l’itinéraire',
              icon: Icons.directions_rounded,
              onPressed: () => launchUrl(
                Uri.parse('https://www.google.com/maps/dir/?api=1&destination=${live.lat},${live.lng}'),
                mode: LaunchMode.externalApplication,
              ),
            ),
          ],
          const SizedBox(height: 16),
          if (live.status == 'delivering' || live.isDepositCollecting)
            PrimaryButton(
              label: live.isWithdrawal ? 'Scanner le QR du client' : 'Scanner le QR du client VIP',
              icon: Icons.qr_code_scanner_rounded,
              onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => DeliveryScanPage(expected: live))),
            )
          else if (live.status == 'deposit_in_progress')
            const SoftCard(
              color: AppColors.brandSoft,
              child: Text('Dépôt en cours. L’administrateur confirmera la fin du dépôt.', style: TextStyle(fontWeight: FontWeight.w700)),
            )
          else
            SoftCard(
              color: AppColors.mintSoft,
              child: Text(
                live.isWithdrawal ? 'Cette livraison est terminée.' : 'Cette collecte est terminée.',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
            ),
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
      final success = completed.isWithdrawal ? 'Retrait réussi' : 'Collecte enregistrée';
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
                : 'Scannez le QR du client VIP. Vous repartez ensuite avec l’argent.',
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
