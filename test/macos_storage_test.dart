import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:media_scaler/services/macos_storage.dart';

void main() {
  test('a failed import preserves the source and a retry never overwrites newer settings', () async {
    final directory = await Directory.systemTemp.createTemp('media-settings-');
    addTearDown(() => directory.delete(recursive: true));
    final store = MacFilePreferences(directory);
    final original = {
      'flutter.resizeMultiplier': 0.5,
      'flutter.aiMultiplier': 3,
    };
    await expectLater(
      store.initialize(() async => throw StateError('legacy read failed')),
      throwsStateError,
    );
    await store.initialize(() async => original);
    expect(await store.getAll(), original);
    await Future.wait([
      store.setValue('Double', 'flutter.resizeMultiplier', 1.5),
      store.setValue('String', 'flutter.themeMode', 'dark'),
    ]);
    final reopened = MacFilePreferences(directory);
    await reopened.initialize(
      () async => throw StateError('must not migrate again'),
    );
    expect(await reopened.getAll(), {
      'flutter.resizeMultiplier': 1.5,
      'flutter.aiMultiplier': 3,
      'flutter.themeMode': 'dark',
    });
    expect(original['flutter.resizeMultiplier'], 0.5);
  });
}
