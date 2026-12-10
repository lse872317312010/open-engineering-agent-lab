function oeal_simulink_fmu_launch()
% Test the real optional capability in the same process that runs the pulse.
    out = getenv('OEAL_FMU_OUTPUT');
    token = getenv('OEAL_FMU_TOKEN');
    assert(isfolder(out) && ~isempty(token), 'Invocation context missing.');
    result = struct('schema', 1, 'token', token, 'arch', computer('arch'), ...
        'release', version('-release'), 'status', '', 'reason', '');
    if ~strcmp(result.arch, 'glnxa64') || ~strcmp(result.release, '2026a')
        emit('blocked', 'matlab_runtime_incompatible');
        return
    end

    product = ver('simulink');
    if isempty(product) && isempty(which('simulink'))
        emit('unavailable', 'simulink_not_installed');
        return
    end
    % Testing for a feature is not a checkout; use the documented return value.
    [checkedOut, ~] = license('checkout', 'Simulink');
    if checkedOut == 0
        emit('unavailable', 'simulink_checkout_refused');
        return
    end
    assert(checkedOut == 1, 'Unexpected Simulink checkout status.');
    lastwarn('');
    load_system('simulink');
    fmu = getSimulinkBlockHandle('simulink_extras/FMU Import/FMU', true);
    [warningText, ~] = lastwarn;
    assert(fmu ~= -1 && isempty(warningText), 'FMU capability preflight failed.');
    emit('started', 'simulink_checked_out');
    oeal_simulink_fmu_smoke(getenv('OEAL_FMU_BUNDLE'), out);

    function emit(status, reason)
        result.status = status;
        result.reason = reason;
        f = fopen(fullfile(out, 'matlab-attempt.json'), 'w');
        assert(f > 0, 'Capability receipt could not be created.');
        closeFile = onCleanup(@() fclose(f)); %#ok<NASGU>
        fprintf(f, '%s\n', jsonencode(result));
    end
end
