// Standalone observer for the pinned xFEMM build. Write no solver inputs.
#include <array>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <limits>
#include <set>
#include <vector>

#include "fpproc.h"

using Values = std::vector<double>;

static Values solve_mask(FPProc& model, int equation) {
    model.bHasMask = false;
    model.WeightingScheme = equation;
    if (!model.MakeMask() || !model.bHasMask)
        throw std::runtime_error("mask solve failed");
    Values result;
    for (const auto& node : model.meshnode) {
        if (!std::isfinite(node.msk))
            throw std::runtime_error("invalid weight");
        result.push_back(node.msk);
    }
    return result;
}

static double torque(FPProc& model) {
    const auto value = model.BlockIntegral(22);
    if (!std::isfinite(Re(value)) || Im(value) != 0.0)
        throw std::runtime_error("invalid torque");
    return Re(value) * 0.05;
}

int main(int argc, char** argv) try {
    static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559);
    FPProc model;
    if (argc != 2 || !model.OpenDocument(argv[1]) || model.Frequency != 0 ||
        model.Depth != 1 || model.LengthUnits != 3 || model.problemType != femm::PLANAR ||
        model.WeightingScheme != 0 || model.meshnode.size() != 19715 ||
        model.meshelem.size() != 37930 || model.blocklist.size() != 36)
        throw std::runtime_error("unexpected solution");

    std::set<int> selected;
    for (auto& block : model.blocklist) {
        const int group = block.InGroup;
        if (block.IsSelected)
            throw std::runtime_error("expected empty selection");
        if ((group >= 20 && group <= 28) || (group >= 220 && group <= 227)) {
            block.ToggleSelect();
            if (!block.IsSelected || !selected.insert(group).second)
                throw std::runtime_error("unexpected selection");
        }
    }
    if (selected != std::set<int>{20, 220, 221, 222, 223, 224, 225, 226, 227})
        throw std::runtime_error("unexpected rotor groups");

    const auto native = solve_mask(model, 0);
    Values readings{torque(model)};
    Values all = native;
    // 5 selects both default branches at the pinned revision only. See MASK.md.
    for (int equation : {5, 1, 2}) {
        const auto values = solve_mask(model, equation);
        all.insert(all.end(), values.begin(), values.end());
        readings.push_back(torque(model));
        for (size_t i = 0; i < values.size(); ++i) {
            const double bit = values[i] > 0.5 ? 1.0 : 0.0;
            if (equation == 5 && bit != native[i])
                throw std::runtime_error("native threshold mismatch");
            model.meshnode[i].msk = bit;
        }
        readings.push_back(torque(model));
    }
    std::FILE* target = std::fopen("mask.bin", "wbx");
    if (!target)
        throw std::runtime_error("expected new mask.bin");
    const bool written =
        std::fwrite(readings.data(), sizeof(double), readings.size(), target) == readings.size() &&
        std::fwrite(all.data(), sizeof(double), all.size(), target) == all.size();
    if (std::fclose(target) != 0 || !written)
        throw std::runtime_error("short write");
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
