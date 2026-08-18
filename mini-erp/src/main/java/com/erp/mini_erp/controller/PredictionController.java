package com.erp.mini_erp.controller;

import com.erp.mini_erp.model.Prediction;
import com.erp.mini_erp.repository.PredictionRepository;
import com.erp.mini_erp.service.MLService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/predictions")
@CrossOrigin(origins = "*")
@RequiredArgsConstructor
public class PredictionController {

    private final PredictionRepository repo;
    private final MLService mlService;

    @GetMapping
    public List<Prediction> getAll() {
        return repo.findByConfianceGreaterThanEqual(0.80);
    }

    @GetMapping("/decision/{decision}")
    public List<Prediction> getByDecision(@PathVariable String decision) {
        return repo.findByDecision(decision);
    }

    @PostMapping("/run")
    public String runNow() {
        mlService.runPredictions();
        return "Prédictions lancées avec succès";
    }
}