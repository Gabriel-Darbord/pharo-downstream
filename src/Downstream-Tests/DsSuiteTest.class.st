Class {
	#name : 'DsSuiteTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'tests' }
DsSuiteTest >> testOrderIsAlwaysTheSame [

	| suite |
	suite := DsSuite new addTests: (#( testSkip testError testPass ) collect: [ :each | DsSample selector: each ]).
	self assert: (suite shuffledTests collect: [ :each | each selector ] as: Array) equals: #( testError testPass testSkip )
]
