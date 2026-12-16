import 'dart:convert';
import 'dart:io';

import 'package:path/path.dart' as p;
import 'package:shared_preferences_platform_interface/shared_preferences_platform_interface.dart';
import 'package:shared_preferences_platform_interface/types.dart';

Directory? managedMacDataDirectory;

Future<void> configureMacOSStorage() async {
  if (!Platform.isMacOS) return;
  final contents = p.dirname(p.dirname(Platform.resolvedExecutable));
  final runtime = File(p.join(contents, 'Resources', 'runtime.json'));
  if (!await runtime.exists()) return;
  final config = jsonDecode(await runtime.readAsString());
  if (config is! Map ||
      config['id'] != 'media-scaler' ||
      config['data_mode'] != 'portable') {
    throw const FormatException('Invalid Media Scaler runtime configuration');
  }
  final relative = config['data_relative'];
  if (relative is! String || relative.isEmpty || p.isAbsolute(relative)) {
    throw const FormatException('Invalid Media Scaler data path');
  }
  final bundleDirectory = p.dirname(p.dirname(contents));
  final data = Directory(p.normalize(p.join(bundleDirectory, relative)));
  // The deployment tool provisions the data directory. Do not create a new
  // one at an unintended location if someone moves the managed bundle.
  if (!await data.exists()) {
    throw FileSystemException('Managed data directory unavailable', data.path);
  }
  final store = MacFilePreferences(data);
  await store.initialize(SharedPreferencesStorePlatform.instance.getAll);
  SharedPreferencesStorePlatform.instance = store;
  managedMacDataDirectory = data;
}

/// Only the managed bundle uses this store. The downloadable app retains
/// the native UserDefaults domain and its existing preferences.
class MacFilePreferences extends SharedPreferencesStorePlatform {
  MacFilePreferences(this.directory);

  final Directory directory;
  File get _file => File(p.join(directory.path, 'shared_preferences.json'));

  Future<void> initialize(
    Future<Map<String, Object>> Function() readLegacy,
  ) async {
    if (_file.existsSync()) return;
    final legacy = await readLegacy();
    _locked(() {
      if (!_file.existsSync()) _write(legacy);
    });
  }

  T _locked<T>(T Function() action) {
    final lock = File(p.join(directory.path, '.preferences.lock'))
        .openSync(mode: FileMode.append);
    try {
      lock.lockSync(FileLock.blockingExclusive);
      return action();
    } finally {
      lock.closeSync();
    }
  }

  Map<String, Object> _read() {
    final data = jsonDecode(_file.readAsStringSync()) as Map<String, dynamic>;
    return data.map(
      (key, value) =>
          MapEntry(key, value is List ? value.cast<String>() : value as Object),
    );
  }

  void _write(Map<String, Object> data) {
    final stage = directory.createTempSync('.preferences-');
    try {
      final file = File(p.join(stage.path, 'settings.json'));
      file.writeAsStringSync(jsonEncode(data), flush: true);
      file.renameSync(_file.path);
    } finally {
      stage.deleteSync(recursive: true);
    }
  }

  bool _matches(String key, PreferencesFilter filter) =>
      key.startsWith(filter.prefix) &&
      (filter.allowList == null || filter.allowList!.contains(key));

  @override
  Future<Map<String, Object>> getAll() => getAllWithParameters(
    GetAllParameters(filter: PreferencesFilter(prefix: 'flutter.')),
  );

  @override
  Future<Map<String, Object>> getAllWithParameters(
    GetAllParameters parameters,
  ) async =>
      _read()..removeWhere((key, _) => !_matches(key, parameters.filter));

  @override
  Future<bool> clear() => clearWithParameters(
    ClearParameters(filter: PreferencesFilter(prefix: 'flutter.')),
  );

  @override
  Future<bool> clearWithParameters(ClearParameters parameters) => _update(
    (data) => data.removeWhere((key, _) => _matches(key, parameters.filter)),
  );

  @override
  Future<bool> remove(String key) => _update((data) => data.remove(key));

  @override
  Future<bool> setValue(String valueType, String key, Object value) =>
      _update((data) => data[key] = value);

  Future<bool> _update(void Function(Map<String, Object>) change) async =>
      _locked(() {
        final data = _read();
        change(data);
        _write(data);
        return true;
      });
}
