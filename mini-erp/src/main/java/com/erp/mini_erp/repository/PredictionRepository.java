package com.erp.mini_erp.repository;

import com.erp.mini_erp.model.Prediction;
import org.springframework.data.mongodb.repository.MongoRepository;

import java.util.List;

public interface PredictionRepository extends MongoRepository<Prediction, String> {
    List<Prediction> findByConfianceGreaterThanEqual(Double confiance);

    List<Prediction> findByDecision(String decision);
}