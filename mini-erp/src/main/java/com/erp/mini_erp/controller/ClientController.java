package com.erp.mini_erp.controller;

import com.erp.mini_erp.model.Client;
import com.erp.mini_erp.repository.ClientRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/clients")
@CrossOrigin(origins = "*")
@RequiredArgsConstructor
public class ClientController {
    private final ClientRepository repo;

    @GetMapping
    public List<Client> getAll() { return repo.findAll(); }
    @PostMapping
    public Client create(@RequestBody Client c) { return repo.save(c); }
    @DeleteMapping("/{id}") public void delete(@PathVariable String id) { repo.deleteById(id); }
}