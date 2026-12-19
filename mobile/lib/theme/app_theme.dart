import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';

class AppColors {
  static const night = Color(0xFF0E203B);
  static const brand = Color(0xFFFF6A00);
  static const brandSoft = Color(0xFFFFF1E8);
  static const mint = Color(0xFF15C99A);
  static const mintSoft = Color(0xFFE8FBF5);
  static const mist = Color(0xFFF2F5F9);
  static const danger = Color(0xFFE11D48);
  static const dangerSoft = Color(0xFFFFE8EE);
  static const waiting = Color(0xFFF59E0B);
  static const waitingSoft = Color(0xFFFFF6E5);
  static const muted = Color(0xFF64748B);
  static const line = Color(0xFFE6ECF2);
  static const ink = Color(0xFF152033);
  static const vipInk = Color(0xFF1A1408);
  static const vipDeep = Color(0xFF2A1F0C);
  static const vipBronze = Color(0xFF6B4E16);
  static const vipGold = Color(0xFFE8C872);
  static const vipGoldDeep = Color(0xFFC9A227);
  static const vipCream = Color(0xFFFFF6DE);
  static const vipSoft = Color(0xFFFFF1C9);
}

/// Style permanent de la barre de statut (heure, réseau, batterie).
const kFastCashSystemUi = SystemUiOverlayStyle(
  statusBarColor: Colors.transparent,
  statusBarIconBrightness: Brightness.dark,
  statusBarBrightness: Brightness.light,
  systemNavigationBarColor: Colors.white,
  systemNavigationBarIconBrightness: Brightness.dark,
  systemNavigationBarContrastEnforced: true,
);

ThemeData buildTheme() {
  final base = ThemeData(
    useMaterial3: true,
    brightness: Brightness.light,
    scaffoldBackgroundColor: Colors.white,
    colorScheme: ColorScheme.fromSeed(seedColor: AppColors.brand, primary: AppColors.brand, surface: Colors.white),
    splashFactory: InkRipple.splashFactory,
  );
  return base.copyWith(
    textTheme: GoogleFonts.interTextTheme(base.textTheme).apply(bodyColor: AppColors.ink, displayColor: AppColors.night),
    appBarTheme: const AppBarTheme(
      backgroundColor: Colors.white,
      foregroundColor: AppColors.night,
      elevation: 0,
      scrolledUnderElevation: 0,
      systemOverlayStyle: kFastCashSystemUi,
    ),
    dividerColor: AppColors.line,
  );
}
