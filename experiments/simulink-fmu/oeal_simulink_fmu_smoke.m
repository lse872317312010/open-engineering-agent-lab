function oeal_simulink_fmu_smoke(bundle, out)
% Test the existing native Linux FMU as a guest, without exporting a model.
    assert(strcmp(computer('arch'), 'glnxa64'), 'This FMU contains a Linux x86-64 binary.');
    fixture = jsondecode(fileread(fullfile(bundle, 'fixture.json')));
    addpath(bundle);
    if ~isfolder(out), mkdir(out); end
    warningCounts = [run_pulse(fixture, 0, fullfile(out, 'simulink.csv')), ...
        run_pulse(fixture, fixture.delay_ticks, fullfile(out, 'simulink-delayed.csv'))];
    fid = fopen(fullfile(out, 'simulink.json'), 'w');
    assert(fid > 0, 'Could not write Simulink runtime metadata.');
    clean = onCleanup(@() fclose(fid)); %#ok<NASGU>
    fprintf(fid, '%s\n', jsonencode(struct('arch', computer('arch'), ...
        'release', version('-release'), 'version', version, ...
        'simulation_warning_counts', warningCounts)));
end

function warningCount = run_pulse(f, delay, destination)
    model = 'oeal_fmu_import_smoke';
    new_system(model);
    closeModel = onCleanup(@() close_system(model, 0)); %#ok<NASGU>
    dt = sprintf('%.17g', f.dt_s);
    set_param(model, 'SolverType', 'Fixed-step', 'Solver', 'FixedStepDiscrete', ...
        'FixedStep', dt, 'StopTime', sprintf('%.17g', f.ticks*f.dt_s), ...
        'ReturnWorkspaceOutputs', 'on', 'UnitsInconsistencyMsg', 'warning');
    fmu = add_block('simulink_extras/FMU Import/FMU', [model '/Plant'], ...
        'FMUName', 'oeal-joint.fmu');
    set_param(fmu, 'FMUSampleTime', dt, 'FMUInputMapping', 'Flat', ...
        'FMUOutputMapping', 'Flat');
    ports = get_param(fmu, 'PortHandles');
    % The fixture uses the checked-in flat XML ordering, not a guessed bus layout.
    assert(numel(ports.Inport) == 4 && numel(ports.Outport) == 13, ...
        'Unexpected import of the frozen joint FMU port layout.');
    % Zero-valued voltage, torque and power still have different physical units.
    zeroInputs = {'VdZero', 'V', 1; 'LoadZero', 'N*m', 3; 'BoardZero', 'W', 4};
    for k = 1:size(zeroInputs, 1)
        name = zeroInputs{k, 1};
        add_block('simulink/Sources/Constant', [model '/' name], 'Value', '0');
        add_block('simulink/Signal Attributes/Signal Specification', ...
            [model '/' name 'Unit'], 'Unit', zeroInputs{k, 2});
        add_line(model, [name '/1'], [name 'Unit/1']);
        add_line(model, [name 'Unit/1'], sprintf('Plant/%d', zeroInputs{k, 3}));
    end
    add_block('simulink/Math Operations/Sum', [model '/Voltage'], 'Inputs', '++');
    add_block('simulink/Signal Attributes/Signal Specification', ...
        [model '/VoltageUnit'], 'Unit', 'V');
    set_step(model, 'On', (f.on_tick+delay)*f.dt_s, '1', dt);
    set_step(model, 'Off', (f.off_tick+delay)*f.dt_s, '-1', dt);
    add_line(model, 'On/1', 'Voltage/1');
    add_line(model, 'Off/1', 'Voltage/2');
    add_line(model, 'Voltage/1', 'VoltageUnit/1');
    add_line(model, 'VoltageUnit/1', 'Plant/2');  % vq_v
    names = {'vq_v', 'id_a', 'iq_a', 'shaft_nm'};
    sources = {'VoltageUnit/1', 'Plant/1', 'Plant/2', 'Plant/13'};
    for k = 1:numel(names)
        add_block('simulink/Sinks/To Workspace', [model '/' names{k}], ...
            'VariableName', names{k}, 'SaveFormat', 'Structure With Time');
        add_line(model, sources{k}, [names{k} '/1']);
    end
    for k = 3:12
        block = sprintf('Unused%d', k);
        add_block('simulink/Sinks/Terminator', [model '/' block]);
        add_line(model, sprintf('Plant/%d', k), [block '/1']);
    end
    result = sim(model);
    warningCount = numel(result.SimulationMetadata.ExecutionInfo.WarningDiagnostics);
    assert(warningCount == 0, ...
        'The frozen interoperability fixture must run without simulation warnings.');
    data = table;
    for k = 1:numel(names)
        s = result.get(names{k});
        if k == 1
            data.time_s = s.time(:);
        else
            assert(isequal(data.time_s, s.time(:)), 'Logged ports have different clocks.');
        end
        data.(names{k}) = s.signals.values(:);
    end
    writetable(data, destination);
end

function set_step(model, name, when, final, dt)
    add_block('simulink/Sources/Step', [model '/' name], 'Time', sprintf('%.17g', when), ...
        'Before', '0', 'After', final, 'SampleTime', dt);
end
