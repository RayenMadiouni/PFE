package com.erp.mini_erp.model;

import lombok.Data;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import java.time.LocalDateTime;

@Data
@Document(collection = "clients")
public class Client {
    @Id
    private String id;
    private String name;
    private String email;
    private String phone;
    private String region;
    private String segment;
    private String customerType;
    private Double totalPurchases;
    private LocalDateTime createdAt = LocalDateTime.now();
}